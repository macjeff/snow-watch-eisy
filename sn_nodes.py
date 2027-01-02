"""Snow Watch: National Weather Service forecast, NOAA snow depth analysis and
Local Storm Reports (through the Iowa Environmental Mesonet)."""
import calendar
import datetime
import html
import json
import math
import os
import re
import threading
import time
import urllib.parse
import urllib.request

import udi_interface

import wordbook

LOGGER = udi_interface.LOGGER
LOCK = threading.RLock()
POINTS = 'https://api.weather.gov/points/%.4f,%.4f'
DEPTH = ('https://mapservices.weather.noaa.gov/raster/rest/services/snow/NOHRSC_Snow_Analysis/'
         'MapServer/identify?')
REPORTS = 'https://mesonet.agron.iastate.edu/geojson/lsr.geojson?states=%s&hours=48'
ALERTS = 'https://api.weather.gov/alerts/active?point=%.4f,%.4f'
ZONE_ALERTS = 'https://api.weather.gov/alerts/active?zone=%s'
ZIP_URL = 'https://api.zippopotam.us/us/%s'
ADDRESS_URL = ('https://geocoding.geo.census.gov/geocoder/locations/onelineaddress'
               '?benchmark=Public_AR_Current&format=json&address=%s')
AGENT = 'eisy-snow-watch'
DAYS = ('Snow Today', 'Snow Tomorrow', 'Snow Day 3', 'Snow Day 4', 'Snow Day 5', 'Snow Day 6', 'Snow Day 7')
NEAR_STATES = (
    'AL:FL,GA,MS,TN AK: AZ:CA,CO,NV,NM,UT AR:LA,MO,MS,OK,TN,TX CA:AZ,NV,OR CO:AZ,KS,NE,NM,OK,UT,WY CT:MA,NY,RI '
    'DE:MD,NJ,PA DC:MD,VA FL:AL,GA GA:AL,FL,NC,SC,TN HI: ID:MT,NV,OR,UT,WA,WY IL:IA,IN,KY,MO,WI IN:IL,KY,MI,OH '
    'IA:IL,MN,MO,NE,SD,WI KS:CO,MO,NE,OK KY:IL,IN,MO,OH,TN,VA,WV LA:AR,MS,TX ME:NH MD:DC,DE,PA,VA,WV '
    'MA:CT,NH,NY,RI,VT MI:IN,OH,WI MN:IA,ND,SD,WI MS:AL,AR,LA,TN MO:AR,IA,IL,KS,KY,NE,OK,TN MT:ID,ND,SD,WY '
    'NE:CO,IA,KS,MO,SD,WY NV:AZ,CA,ID,OR,UT NH:MA,ME,VT NJ:DE,NY,PA NM:AZ,CO,OK,TX,UT NY:CT,MA,NJ,PA,VT '
    'NC:GA,SC,TN,VA ND:MN,MT,SD OH:IN,KY,MI,PA,WV OK:AR,CO,KS,MO,NM,TX OR:CA,ID,NV,WA PA:DE,MD,NJ,NY,OH,WV '
    'RI:CT,MA SC:GA,NC SD:IA,MN,MT,ND,NE,WY TN:AL,AR,GA,KY,MO,MS,NC,VA TX:AR,LA,NM,OK UT:AZ,CO,ID,NM,NV,WY '
    'VT:MA,NH,NY VA:DC,KY,MD,NC,TN,WV WA:ID,OR WV:KY,MD,OH,PA,VA WI:IA,IL,MI,MN WY:CO,ID,MT,NE,SD,UT PR: VI:')


def fetch(url, timeout=40):
    req = urllib.request.Request(url, headers={'User-Agent': AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read(12000000).decode('utf-8', 'replace')


def miles(a, b):
    lat1, lon1, lat2, lon2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 3958.8 * 2 * math.asin(min(1.0, math.sqrt(h)))


def stamp(text):
    """ISO time with offset -> seconds."""
    return datetime.datetime.fromisoformat(text.replace('Z', '+00:00')).timestamp()


def local_day(seconds):
    return datetime.date.fromtimestamp(seconds)


def hours_of(duration):
    m = re.fullmatch(r'P(?:(\d+)D)?(?:T(?:(\d+)H)?)?', duration)
    return max(1, int(m.group(1) or 0) * 24 + int(m.group(2) or 0)) if m else 1


def daily_snow(values, today):
    """NWS grid periods (millimetres) -> {day number: inches}, split by hour."""
    out = {}
    for v in values:
        begin, duration = v['validTime'].split('/')
        hours = hours_of(duration)
        start = stamp(begin)
        for h in range(hours):
            n = (local_day(start + h * 3600) - today).days
            if 0 <= n < 7:
                out[n] = out.get(n, 0.0) + float(v['value'] or 0) / hours / 25.4
    return out


def daily_outlook(periods, today):
    """NWS forecast periods -> {day number: (mentions snow, chance)}."""
    out = {}
    for p in periods:
        n = (local_day(stamp(p['startTime'])) - today).days
        if 0 <= n < 7:
            words = str(p.get('shortForecast') or '')
            snow = bool(re.search('snow|flurr|blizzard', words, re.I))
            chance = int((p.get('probabilityOfPrecipitation') or {}).get('value') or 0)
            old = out.get(n, (False, 0))
            out[n] = (old[0] or snow, max(old[1], chance))
    return out


def day_values(n, today, amounts, outlook):
    inches = round(amounts.get(n, 0.0), 1)
    snow, chance = outlook.get(n, (False, 0))
    if inches >= 4:
        kind = 3
    elif inches >= 1:
        kind = 2
    elif inches >= 0.1:
        kind = 1
    else:
        kind = 4 if snow else 0
    return {'ST': kind, 'GV1': inches, 'GV2': (today + datetime.timedelta(days=n)).weekday(), 'GV3': chance}


def measured(text, here, radius, now):
    """(largest snowfall report in 24 h, in 48 h, where)"""
    best = {24: (0.0, ''), 48: (0.0, '')}
    for f in json.loads(text)['features']:
        p = f['properties']
        try:
            if str(p.get('typetext')).upper() != 'SNOW':
                continue
            if miles(here, (float(p['lat']), float(p['lon']))) > radius:
                continue
            size = float(p.get('magf') or p.get('magnitude') or 0)
            when = calendar.timegm(time.strptime(p['valid'], '%Y-%m-%dT%H:%M:%SZ'))
        except (KeyError, TypeError, ValueError):
            continue
        for hours in (24, 48):
            if now - when <= hours * 3600 and size > best[hours][0]:
                best[hours] = (size, '%s, %s %s' % (p.get('city') or '', p.get('county') or '', p.get('st') or ''))
    return best[24][0], best[48][0], best[24][1] or best[48][1]


def depth_inches(text):
    for r in json.loads(text).get('results') or []:
        value = (r.get('attributes') or {}).get('Service Pixel Value')
        try:
            return round(max(0.0, float(value)) * 39.3701, 1)
        except (TypeError, ValueError):
            return 0.0
    return 0.0


def depth_url(here):
    lat, lon = here
    return DEPTH + urllib.parse.urlencode({
        'geometry': '%.4f,%.4f' % (lon, lat), 'geometryType': 'esriGeometryPoint', 'sr': 4326, 'layers': 'all:3',
        'tolerance': 1, 'mapExtent': '%.4f,%.4f,%.4f,%.4f' % (lon - 1, lat - 1, lon + 1, lat + 1),
        'imageDisplay': '400,400,96', 'returnGeometry': 'false', 'f': 'json'})


# event name -> alert number
EVENTS = {'Winter Storm Warning': 1, 'Winter Storm Watch': 2, 'Winter Weather Advisory': 3, 'Ice Storm Warning': 4,
          'Blizzard Warning': 5, 'Snow Squall Warning': 6, 'Freezing Rain Advisory': 7, 'Freezing Fog Advisory': 7,
          'Lake Effect Snow Warning': 8, 'Lake Effect Snow Advisory': 8, 'Lake Effect Snow Watch': 8,
          'Extreme Cold Warning': 10, 'Extreme Cold Watch': 10, 'Cold Weather Advisory': 10,
          'Wind Chill Warning': 10, 'Wind Chill Watch': 10, 'Wind Chill Advisory': 10}
WINTER_WORDS = re.compile(r'\b(snow\w*|sleet|wintry|freezing rain|freezing drizzle|black ice|icy|ice|flurr\w*)\b', re.I)
# most important first
ORDER = (5, 4, 1, 6, 8, 2, 3, 7, 9, 10, 11)


def alert_kind(props):
    """Alert number for a winter alert, or None. Statements are kept only when their words are about winter."""
    event = str(props.get('event') or '')
    if event in EVENTS:
        return EVENTS[event]
    if re.search('winter|blizzard|snow|ice storm|sleet', event, re.I):
        return 11
    if event == 'Special Weather Statement':
        words = ' '.join(str(props.get(k) or '') for k in ('headline', 'description', 'instruction'))
        words += ' ' + ' '.join((props.get('parameters') or {}).get('NWSheadline') or [])
        if WINTER_WORDS.search(words):
            return 9
    return None


def parse_alerts(text, now):
    out = []
    for f in json.loads(text).get('features') or []:
        props = f.get('properties') or {}
        kind = alert_kind(props)
        if kind is None:
            continue
        until = props.get('ends') or props.get('expires')
        left = int((stamp(until) - now) // 60) if until else 0
        if until and left <= 0:
            continue
        head = ' '.join((props.get('parameters') or {}).get('NWSheadline') or []) or str(props.get('headline') or '')
        details = ' '.join(str(props.get('description') or '').split())
        item = {'kind': kind, 'left': min(100000, left), 'head': head, 'details': details,
                'until': stamp(until) if until else 0, 'event': str(props.get('event') or 'Winter alert'),
                'full': [str(props.get(k) or '').strip() for k in ('areaDesc', 'description', 'instruction')],
                'todo': ' '.join(str(props.get('instruction') or '').split()),
                'area': ' '.join(str(props.get('areaDesc') or '').split())}
        if all(o['kind'] != kind or o['head'] != head for o in out):
            out.append(item)
    return sorted(out, key=lambda a: ORDER.index(a['kind']))


# long text is spread over several boxes, cut between words
DETAIL_BOXES = ('GV3', 'GV4', 'GV5', 'GV6', 'GV7', 'GV8')
BOX = 220
MORE = ' ... (more at weather.gov)'


def pieces(text, count, size=BOX):
    text, out = str(text or '').strip(), []
    while text and len(out) < count:
        if len(text.encode('utf-8')) <= size:
            out.append(text)
            text = ''
            break
        cut = text.rfind(' ', 0, size + 1)
        cut = cut if cut > 0 else size
        out.append(text[:cut])
        text = text[cut:].lstrip()
    if text and out:
        last = out[-1][:size - len(MORE)]
        out[-1] = (last[:last.rfind(' ')] if ' ' in last else last) + MORE
    return out + [''] * (count - len(out))


class Alert(udi_interface.Node):
    id = 'alert'
    drivers = [
        {'driver': 'ST', 'value': 0, 'uom': 25, 'name': 'Alert'},
        {'driver': 'GV1', 'value': 0, 'uom': 45, 'name': 'Minutes Left'},
        {'driver': 'GV2', 'value': 0, 'uom': 25, 'name': 'Headline'},
        {'driver': 'GV9', 'value': 0, 'uom': 25, 'name': 'What To Do'},
        {'driver': 'GV10', 'value': 0, 'uom': 25, 'name': 'Area'},
        {'driver': 'GV3', 'value': 0, 'uom': 25, 'name': 'Details 1'},
        {'driver': 'GV4', 'value': 0, 'uom': 25, 'name': 'Details 2'},
        {'driver': 'GV5', 'value': 0, 'uom': 25, 'name': 'Details 3'},
        {'driver': 'GV6', 'value': 0, 'uom': 25, 'name': 'Details 4'},
        {'driver': 'GV7', 'value': 0, 'uom': 25, 'name': 'Details 5'},
        {'driver': 'GV8', 'value': 0, 'uom': 25, 'name': 'Details 6'},
    ]
    commands = {}


def show_alert(node, a):
    a = a or {}
    node.setDriver('ST', a.get('kind', 0))
    node.setDriver('GV1', a.get('left', 0))
    wordbook.show(node, 'GV2', 'sn_text', a.get('head', ''))
    wordbook.show(node, 'GV9', 'sn_text', pieces(a.get('todo'), 1)[0])
    wordbook.show(node, 'GV10', 'sn_text', pieces(a.get('area'), 1)[0])
    for driver, text in zip(DETAIL_BOXES, pieces(a.get('details'), len(DETAIL_BOXES))):
        wordbook.show(node, driver, 'sn_text', text)


class Now(udi_interface.Node):
    id = 'now'
    drivers = [
        {'driver': 'ST', 'value': 0, 'uom': 25, 'name': 'Ground'},
        {'driver': 'GV1', 'value': 0, 'uom': 105, 'name': 'Snow Depth'},
        {'driver': 'GV2', 'value': 0, 'uom': 105, 'name': 'New Snow Last 24 Hours'},
        {'driver': 'GV3', 'value': 0, 'uom': 105, 'name': 'New Snow Last 48 Hours'},
        {'driver': 'GV4', 'value': 0, 'uom': 105, 'name': 'Forecast Next 3 Days'},
        {'driver': 'GV5', 'value': 0, 'uom': 25, 'name': 'Biggest Report From'},
    ]
    commands = {}


class Day(udi_interface.Node):
    id = 'day'
    drivers = [
        {'driver': 'ST', 'value': 0, 'uom': 25, 'name': 'Forecast'},
        {'driver': 'GV1', 'value': 0, 'uom': 105, 'name': 'Expected Snow'},
        {'driver': 'GV2', 'value': 0, 'uom': 25, 'name': 'Day'},
        {'driver': 'GV3', 'value': 0, 'uom': 51, 'name': 'Chance Of Precipitation'},
    ]
    commands = {}


def set_notices(ctl):
    """The problem message, then the full text of each alert, on the plugin's page."""
    wanted = {}
    if getattr(ctl, '_note', ''):
        wanted['sn'] = ctl._note
    params = getattr(ctl, '_params', {}) or {}
    if str(params.get('full_text_on_dashboard', 'yes')).strip().lower() not in ('no', 'false', '0'):
        for i, a in enumerate((getattr(ctl, '_alerts', None) or [])[:3]):
            body = '<br><br>'.join(html.escape(x).replace('\\n', '<br>') for x in a['full'] if x)
            wanted['alert%d' % (i + 1)] = '<b>%s</b><br>%s' % (html.escape(a['head'] or a['event']), body)
    if not str((getattr(ctl, '_params', {}) or {}).get('address') or '').strip():
        wanted['address'] = '<b>Snow Watch: type in your street address</b><br>Open Configuration, type your street address in <b>address</b> (for example 100 Main St, Springfield, IL) and press Save Changes. This message goes away when you do.'
    if wanted == getattr(ctl, '_notices', None):
        return
    ctl._notices = wanted
    try:
        ctl.poly.Notices.clear()
        for key, value in wanted.items():
            ctl.poly.Notices[key] = value
    except Exception as ex:
        LOGGER.warning('Snow Watch: notice failed: %s', ex)


def notice(ctl, text):
    ctl._note = text
    set_notices(ctl)


def draw_alerts(ctl):
    """Drop alerts whose end time has passed, then fill the three alert nodes and the page."""
    if getattr(ctl, '_alerts', None) is None:
        return
    now = time.time()
    ctl._alerts = [a for a in ctl._alerts if not a['until'] or a['until'] > now]
    for n in (1, 2, 3):
        a = ctl._alerts[n - 1] if len(ctl._alerts) >= n else None
        if a and a['until']:
            a['left'] = min(100000, int((a['until'] - now) // 60))
        show_alert(ctl._nodes['alert%d' % n], a)
    set_notices(ctl)


def tick(ctl):
    if not getattr(ctl, '_ready', False) or not LOCK.acquire(False):
        return
    try:
        draw_alerts(ctl)
    finally:
        LOCK.release()


def setup(ctl):
    ctl._note = ''
    ctl._notices = None
    ctl._alerts = None
    ctl._last = 0
    ctl._fails = 0
    ctl._nodes = {}
    notice(ctl, '')
    ctl._nodes['now'] = Now(ctl.poly, ctl.address, 'now', 'Snow Now')
    for n, name in enumerate(DAYS):
        ctl._nodes['day%d' % n] = Day(ctl.poly, ctl.address, 'day%d' % n, name)
    for n in (1, 2, 3):
        ctl._nodes['alert%d' % n] = Alert(ctl.poly, ctl.address, 'alert%d' % n, 'Winter Alert %d' % n)
    for node in ctl._nodes.values():
        ctl.poly.addNode(node)
    time.sleep(3)
    ctl._ready = True


def number(value, default, low, high):
    try:
        return min(high, max(low, float(value)))
    except (TypeError, ValueError):
        return default


def find_address(persist_dir, address):
    """Position and state of a street address (US Census), remembered once found."""
    path = os.path.join(persist_dir, 'address.json')
    try:
        with open(path) as f:
            place = json.load(f)
    except (OSError, ValueError):
        place = {}
    if place.get('address') != address:
        reply = json.loads(fetch(ADDRESS_URL % urllib.parse.quote(address)))
        matches = reply['result']['addressMatches']
        if not matches:
            return None
        found = matches[0]
        place = {'address': address, 'lat': round(float(found['coordinates']['y']), 4),
                 'lon': round(float(found['coordinates']['x']), 4), 'state': found['addressComponents']['state']}
        os.makedirs(persist_dir, exist_ok=True)
        with open(path, 'w') as f:
            json.dump(place, f)
    return place


def try_address(persist_dir, params):
    """(address, place or None, what went wrong)"""
    address = ' '.join(str(params.get('address') or '').split())
    if not address:
        return address, None, ''
    try:
        place = find_address(persist_dir, address)
        return address, place, '' if place else 'was not found'
    except Exception as ex:
        LOGGER.warning('Snow Watch: address lookup failed: %s', type(ex).__name__)
        return address, None, 'could not be looked up'


def location(ctl, params):
    """(position, state or '')"""
    lat, lon = str(params.get('latitude') or '').strip(), str(params.get('longitude') or '').strip()
    zip_code = str(params.get('zip_code') or '').strip()[:5]
    place = {}
    ctl._warn = ''
    address, found, why = ('', None, '') if (lat and lon) else try_address(ctl.persist_dir, params)
    if found:
        return (found['lat'], found['lon']), found['state']
    if address:
        if not re.fullmatch(r'\d{5}', zip_code):
            raise ValueError('your address %s; check it or enter a zip_code' % why)
        ctl._warn = 'Snow Watch: your address %s, so the ZIP code is being used. Include street, town and state.' % why
    if re.fullmatch(r'\d{5}', zip_code):
        path = os.path.join(ctl.persist_dir, 'location.json')
        try:
            with open(path) as f:
                place = json.load(f)
        except (OSError, ValueError):
            place = {}
        if place.get('zip') != zip_code:
            found = json.loads(fetch(ZIP_URL % zip_code))['places'][0]
            place = {'zip': zip_code, 'lat': float(found['latitude']), 'lon': float(found['longitude']),
                     'state': found['state abbreviation']}
            with open(path, 'w') as f:
                json.dump(place, f)
    if lat or lon:
        return (float(lat), float(lon)), place.get('state', '')
    if not place:
        raise ValueError('enter your address or 5 digit zip_code in the settings')
    return (place['lat'], place['lon']), place['state']


def states_for(params, state):
    given = re.findall(r'[A-Z]{2}', str(params.get('states') or '').upper())
    if given:
        return given
    near = dict(item.split(':') for item in NEAR_STATES.split())
    return [state] + [s for s in near.get(state, '').split(',') if s] if state else []


def alerts_url(here, props, params):
    """Alerts for the whole county and its zones, or only for the exact spot (area = zip)."""
    zones = sorted(set(str(props.get(k) or '').rsplit('/', 1)[-1] for k in ('forecastZone', 'county', 'fireWeatherZone')) - {''})
    if str(params.get('area') or '').strip().lower() in ('zip', 'point') or not zones:
        return ALERTS % here
    return ZONE_ALERTS % ','.join(zones)


def refresh_now(ctl):
    if not getattr(ctl, '_ready', False):
        return
    with LOCK:
        ctl._last = time.time()
        params = getattr(ctl, '_params', {}) or {}
        try:
            here, state = location(ctl, params)
        except Exception as ex:
            ctl._fails += 1
            ctl.setDriver('ST', 0)
            notice(ctl, 'Snow Watch cannot find your location: %s.' % ex)
            return
        today = datetime.date.today()
        now_node = ctl._nodes['now']
        failed = []
        props = {}
        try:
            props = json.loads(fetch(POINTS % here))['properties']
            grid = json.loads(fetch(props['forecastGridData']))['properties']
            periods = json.loads(fetch(props['forecast']))['properties']['periods']
            amounts = daily_snow(grid['snowfallAmount']['values'], today)
            outlook = daily_outlook(periods, today)
            for n in range(7):
                for driver, value in day_values(n, today, amounts, outlook).items():
                    ctl._nodes['day%d' % n].setDriver(driver, value)
            now_node.setDriver('GV4', round(sum(amounts.get(n, 0.0) for n in range(3)), 1))
        except Exception as ex:
            failed.append('the forecast')
            LOGGER.warning('Snow Watch: forecast: %s', ex)
        try:
            depth = depth_inches(fetch(depth_url(here)))
            now_node.setDriver('GV1', depth)
            now_node.setDriver('ST', 1 if depth >= 0.5 else 0)
        except Exception as ex:
            failed.append('snow depth')
            LOGGER.warning('Snow Watch: depth: %s', ex)
        try:
            states = states_for(params, state)
            if not states:
                raise ValueError('set states in the settings')
            radius = number(params.get('report_miles'), 25, 1, 200)
            day, two, where = measured(fetch(REPORTS % ','.join(states)), here, radius, time.time())
            now_node.setDriver('GV2', day)
            now_node.setDriver('GV3', two)
            wordbook.show(now_node, 'GV5', 'sn_text', where)
        except Exception as ex:
            failed.append('snowfall reports')
            LOGGER.warning('Snow Watch: reports: %s', ex)
        try:
            if not props:
                props = json.loads(fetch(POINTS % here))['properties']
            alerts = parse_alerts(fetch(alerts_url(here, props, params)), time.time())
            ctl._alerts = alerts
            draw_alerts(ctl)
        except Exception as ex:
            failed.append('the winter alerts')
            LOGGER.warning('Snow Watch: alerts: %s', ex)
        if failed:
            ctl._fails += 1
            if ctl._fails >= 24:  # about 2 hours of failed refreshes: the weather service is often slow for a while
                notice(ctl, 'Snow Watch cannot read %s. Values may be old.' % ' and '.join(failed))
        else:
            ctl._fails = 0
            notice(ctl, getattr(ctl, '_warn', ''))
        ctl.setDriver('ST', 0 if len(failed) == 4 else 1)
