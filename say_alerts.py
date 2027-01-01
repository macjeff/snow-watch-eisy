"""Spoken Alexa alerts. Needs the Alexa Devices plugin, version 2.1 or newer (2.2 or newer to name an Echo), on the same eisy;
it picks a small request file up from a shared folder. No key and no ISY access are needed.
Off until the setting alexa_alerts = yes. The same rules as the phone alerts (phone_rules.py) decide
what is spoken; a plugin without that file calls say() itself."""
import json
import logging
import os
import re
import tempfile
import threading
import time

LOGGER = logging.getLogger('udi_interface')

SPOOL_DIR = '/var/tmp/eisy_speak'
SPOOL_WAIT = 120
MAX_TEXT = 300
WARMUP = 180  # seconds, so the first real readings replace the starting values
EVERY = 60


def enabled(p):
    return str((p or {}).get('alexa_alerts', 'no')).strip().lower() in ('yes', 'on', 'true', '1')


def parse(value, device):
    """(text, device, announce). [device 14], [device Jeffs office] or [announce] at the front choose the Echo or a chime."""
    announce = False
    while True:
        m = re.match(r'^\s*\[([^\]]*)\]\s*(.*)$', value, re.S)
        if not m:
            return value.strip(), device, announce
        word = m.group(1).strip().lower()
        d = re.match(r'^device\s+(.+)$', word)
        if d:
            device = _as_device(d.group(1))
        elif word == 'announce':
            announce = True
        value = m.group(2)


def _as_device(value):
    """0 = All Devices, an Echo's number, or an Echo's name (text)."""
    text = ' '.join(str(value or '').split())
    if text.lower() in ('', 'all', 'all devices'):
        return 0
    try:
        return max(0, int(text))
    except ValueError:
        return text


def _device(p):
    """alexa_device: the Echo's number or name from the Alexa Devices Target list; empty, 0 or All = All Devices."""
    return _as_device((p or {}).get('alexa_device', ''))


def _tidy(text):
    text = re.sub(r':\s*(?=[^:]*:)', ', ', str(text))  # "Name: trip: Heavy" reads as "Name, trip: Heavy"
    return ' '.join(text.split()).strip().rstrip('.')


def _folder_check(folder, mine):
    """Say so in the log when Alexa Devices never picked a request up."""
    try:
        for name in os.listdir(folder):
            path = os.path.join(folder, name)
            if name.startswith(mine) and time.time() - os.path.getmtime(path) > SPOOL_WAIT:
                os.unlink(path)
                LOGGER.warning('A spoken alert was not picked up. It needs the Alexa Devices plugin, '
                               'version 2.1 or newer (2.2 or newer to name an Echo), running and signed in to Amazon.')
    except OSError:
        pass


def drop(title, text, device, announce, folder=None):
    """Hand one sentence to Alexa Devices."""
    folder = folder or SPOOL_DIR
    mine = 'say_%s_' % (re.sub(r'[^A-Za-z0-9]', '', title) or 'plugin')
    try:
        os.makedirs(folder, exist_ok=True)
        try:
            os.chmod(folder, 0o777)
        except OSError:
            pass
        _folder_check(folder, mine)
        handle, temp = tempfile.mkstemp(prefix='.say_', dir=folder)
        with os.fdopen(handle, 'w') as f:
            json.dump({'text': text[:MAX_TEXT], 'device': device, 'announce': announce, 'ts': time.time()}, f)
        os.chmod(temp, 0o666)
        os.rename(temp, os.path.join(folder, '%s%d_%s.json' % (mine, time.time() * 1000, os.path.basename(temp)[5:])))
        return True
    except OSError as ex:
        LOGGER.warning('Could not hand the spoken alert to Alexa: %s', ex)
        return False


def say(ctl, p, title, body):
    """Speak one alert now, if alexa_alerts is on. alexa_message = "Heads up. {what}" changes the wording."""
    if not enabled(p):
        return False
    wording = str(p.get('alexa_message', '')).strip()
    text, device, announce = parse(wording if '{what}' in wording else '{what}', _device(p))
    return drop(title, text.replace('{what}', '%s. %s' % (title, _tidy(body))), device, announce)


def _speech_params(p):
    """The settings as phone_alerts.check() should see them for speech."""
    wording = str(p.get('alexa_message', '')).strip()
    text = parse(wording, 0)[0]
    return dict(p, alert_groups='', alert_group='', alert_message=text if '{what}' in text else '')


def _run(ctl, attr):
    import phone_alerts
    from phone_rules import TITLE
    path = os.path.join(ctl.persist_dir, 'alexa_state.json')
    try:
        with open(path, 'r', encoding='utf-8') as f:
            state = json.load(f)
    except Exception:
        state = {}
    time.sleep(WARMUP)
    while True:
        try:
            p = getattr(ctl, attr, None) or {}
            if enabled(p):
                before = dict(state)
                due = [body for _, body in phone_alerts.check(ctl, _speech_params(p), state)]
                if due:
                    _, device, announce = parse(str(p.get('alexa_message', '')), _device(p))
                    more = len(due) - 3
                    text = '%s. %s.' % (TITLE, '. '.join(_tidy(b) for b in due[:3]))
                    if more > 0:
                        text += ' And %d more.' % more
                    drop(TITLE, text, device, announce)
                if state != before:
                    with open(path, 'w', encoding='utf-8') as f:
                        json.dump(state, f)
        except Exception as ex:
            LOGGER.warning('Spoken alert check failed: %s', ex)
        time.sleep(EVERY)


def watch(ctl, attr):
    if not getattr(ctl, '_say_thread', None):
        ctl._say_thread = threading.Thread(target=_run, args=(ctl, attr), daemon=True)
        ctl._say_thread.start()


def test(ctl, attr):
    """Send Test Alert also speaks, when alexa_alerts is on."""
    from phone_rules import TITLE
    if say(ctl, getattr(ctl, attr, None) or {}, TITLE, 'Test alert. Spoken alerts are working.'):
        LOGGER.warning('Spoken test alert handed to Alexa Devices')
