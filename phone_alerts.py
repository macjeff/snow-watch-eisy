"""UD Mobile phone alerts. The eisy sends them (poly.udm_alert); no key is needed.
A watcher reads the plugin's own node values once a minute and alerts when one turns bad,
then once when it is good again. Off until the setting phone_alerts = yes.
What was already sent is kept in persist/ so a restart does not repeat it."""
import json
import logging
import os
import re
import threading
import time

LOGGER = logging.getLogger('udi_interface')

WARMUP = 180  # seconds, so the first real readings replace the starting values
EVERY = 60


def enabled(p):
    return str(p.get('phone_alerts', 'no')).strip().lower() in ('yes', 'on', 'true', '1')


def groups(ctl):
    """UD Mobile push groups the eisy told the plugin about: [{'id':..,'name':..}]."""
    if not getattr(ctl.poly, '_pushGroups', None) and hasattr(ctl.poly, 'getPushGroups'):
        ctl.poly.getPushGroups()  # the answer comes back a moment later
        for _ in range(25):
            if getattr(ctl.poly, '_pushGroups', None):
                break
            time.sleep(0.2)
    return [g for g in (getattr(ctl.poly, '_pushGroups', None) or []) if isinstance(g, dict)]


def send(ctl, title, body, p=None):
    """alert_group empty = the eisy's default phones; otherwise only that UD Mobile group."""
    name = str((p or {}).get('alert_group', '')).strip()
    try:
        if not name:
            ctl.poly.udm_alert(title, body)
            return True
        known = groups(ctl)
        if not known:  # no list from the eisy: UD Mobile takes the group's name as typed
            ctl.poly.udm_alert(title, body, group=name)
            return True
        for g in known:
            if name.lower() in (str(g.get('name', '')).strip().lower(), str(g.get('id', '')).lower()):
                ctl.poly.udm_alert(title, body, group=g['id'])
                return True
        LOGGER.warning('Phone alert not sent: no UD Mobile group called "%s"', name)
    except Exception as ex:
        LOGGER.warning('Phone alert could not be sent: %s', ex)
    return False


def _number(node, driver):
    try:
        return int(float(node.getDriver(driver)))
    except (TypeError, ValueError):
        return None


def _text(node, driver):
    return next((d.get('text') for d in node.drivers if d.get('driver') == driver), None)


def _group(p, node_name):
    """alert_groups = "Name=group, Other name=group2" sends those nodes to their own group."""
    for part in str(p.get('alert_groups', '')).replace(';', ',').split(','):
        name, _, group = part.partition('=')
        if name.strip() and group.strip() and name.strip().lower() in str(node_name).lower():
            return group.strip()
    return str(p.get('alert_group', '')).strip()


def _wording(p, what, usual):
    """alert_message = "There is a {what} at home" replaces the usual wording."""
    message = str(p.get('alert_message', '')).strip()
    if '{what}' not in message:
        return usual
    if str(what)[:1].lower() in 'aeiou':
        message = message.replace('a {what}', 'an {what}').replace('A {what}', 'An {what}')
    return message.replace('{what}', str(what))


def check(ctl, p, state):
    """One pass over the nodes. Changes state and returns the (group, message) pairs that are due."""
    import phone_rules as alert_rules
    quiet = getattr(alert_rules, 'QUIET', ())    # reminders: no "OK again"
    hours = getattr(alert_rules, 'HOURS', {})    # label: (first hour, last hour)
    texts = getattr(alert_rules, 'TEXT', {})     # label: driver whose words are the message
    phrases = getattr(alert_rules, 'PHRASE', {})  # label: words used inside alert_message
    places = getattr(alert_rules, 'WHERE', {})   # label: driver naming the place
    hour = time.localtime().tm_hour
    nodes = list(ctl.poly.nodes())
    skip = {x.strip().rstrip(':').lower() for x in str(p.get('alert_skip', '')).split(',') if x.strip()}
    custom = '{what}' in str(p.get('alert_message', ''))
    connected = _number(ctl, 'ST') != 0
    due = []
    for nodedef, driver, label, bad, words, good in alert_rules.RULES:
        if label.rstrip(':') in skip:
            continue
        if label in hours and not hours[label][0] <= hour < hours[label][1]:
            continue  # held until a sensible hour
        mine = [n for n in nodes if n.id == nodedef and (nodedef == 'controller' or connected)]
        if bad == 'new':  # one alert for each new name among the nodes
            if not mine or time.time() < getattr(ctl, '_test_until', 0) + 120:
                continue  # never send a pretend warning
            now = sorted({str(_text(n, driver)) for n in mine if (_number(n, 'ST') or 0) > 0 and _text(n, driver)})
            key = '%s.%s.names' % (nodedef, driver)
            for name in now:
                if name not in state.get(key, []):
                    due.append((_group(p, ''), _wording(p, name, '%s: %s' % (label, name))))
            state[key] = now
            continue
        for node in mine:
            v = _number(node, driver)
            if v is None:
                continue
            key = '%s.%s' % (node.address, driver)
            was = state.get(key)
            group = _group(p, node.name)
            what = phrases.get(label, {}).get(v) or phrases.get(label, {}).get('any') or '%s %s' % (label.rstrip(':'), words.get(v, v))
            where = _text(node, places[label]) if label in places else None
            if where:
                what = '%s at %s' % (what, where)
            if bad == 'count':  # alert when the number goes up, all clear at zero
                if v > (was or 0):
                    due.append((group, _wording(p, what, '%s: %s %d' % (node.name, label, v))))
                elif v == 0 and was and not custom:
                    due.append((group, '%s: %s back to 0' % (node.name, label)))
                state[key] = v
            elif v in bad:
                text = _text(node, texts.get(label))
                now = '%s|%s' % (v, text) if text else v
                if now != was:
                    usual = '%s: %s' % (node.name, text) if text else '%s: %s %s' % (node.name, label, words.get(v, v))
                    due.append((group, _wording(p, what, usual)))
                state[key] = now
            elif v in good and was is not None:
                if label not in quiet and not custom:
                    due.append((group, '%s: %s OK again (%s)' % (node.name, label, words.get(v, v))))
                del state[key]
    return due


def notice_targets(p):
    """(phone, alexa): the two settings "Alert on plugin problem to UD Mobile" and "... to Alexa"."""
    low = {str(k).strip().lower(): str(v).strip().lower() for k, v in p.items()}
    return tuple(low.get('alert on plugin problem to ' + to, '') in ('yes', 'on', 'true', '1') for to in ('ud mobile', 'alexa'))


def send_notices(ctl, p, state, title):
    """The messages on the plugin's own page: each one is sent once, when it first appears."""
    phone, alexa = notice_targets(p)
    if not (phone or alexa):
        return
    notices = ctl.poly.Notices
    raw = dict(getattr(notices, '_rawdata', None) or {})
    seen = state.get('_notices', [])
    for key in sorted(raw):
        if key in seen or re.match(r'alert\d+$', key):  # warning text: the plugin's own alerts cover it
            continue
        words = re.sub(r'<[^>]*>', ' ', str(raw[key]))
        words = ' '.join(words.split())[:240]
        if not words:
            continue
        if phone:
            send(ctl, title, words, dict(p, alert_group=str(p.get('notice_group', '')).strip() or p.get('alert_group', '')))
        if alexa:
            import say_alerts
            say_alerts.drop(title, '%s. %s' % (title, say_alerts._tidy(words)), say_alerts._device(p), False)
    state['_notices'] = sorted(raw)


def _run(ctl, attr):
    from phone_rules import TITLE
    path = os.path.join(ctl.persist_dir, 'phone_state.json')
    try:
        with open(path, 'r', encoding='utf-8') as f:
            state = json.load(f)
    except Exception:
        state = {}
    time.sleep(WARMUP)
    while True:
        try:
            p = getattr(ctl, attr, None) or {}
            had = list(state.get('_notices', []))
            send_notices(ctl, p, state, TITLE)
            if state.get('_notices', []) != had:
                with open(path, 'w', encoding='utf-8') as f:
                    json.dump(state, f)
            if enabled(p):
                before = dict(state)
                by_group = {}
                for group, body in check(ctl, p, state):
                    by_group.setdefault(group, []).append(body)
                for group, due in by_group.items():
                    if len(due) > 5:  # one summary instead of a flood
                        due = ['%s (and %d more)' % (due[0], len(due) - 1)]
                    for body in due:
                        send(ctl, TITLE, body, dict(p, alert_group=group))
                if state != before:
                    with open(path, 'w', encoding='utf-8') as f:
                        json.dump(state, f)
        except Exception as ex:
            LOGGER.warning('Phone alert check failed: %s', ex)
        time.sleep(EVERY)


def watch(ctl, attr):
    if not getattr(ctl, '_alert_thread', None):
        ctl._alert_thread = threading.Thread(target=_run, args=(ctl, attr), daemon=True)
        ctl._alert_thread.start()


def test(ctl, attr):
    from phone_rules import TITLE
    if send(ctl, TITLE, 'Test alert. Phone alerts are working.', getattr(ctl, attr, None) or {}):
        LOGGER.warning('Test alert sent to UD Mobile')
