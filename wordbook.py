"""Words shown in text boxes. The eisy screen only shows words that are in the
plugin's own list, so each new word is added to the list and the list is sent."""
import json
import os
import threading
import time

import udi_interface

LOGGER = udi_interface.LOGGER
LOCK = threading.RLock()
LIMIT = 200
SETTLE = 5
# the screen puts a backslash before these, so use look-alike characters
LOOKALIKE = str.maketrans({'!': '\u01c3', '#': '\u266f', '=': '\uff1d', ':': '\u2236'})
HERE = os.path.dirname(os.path.abspath(__file__))
BOOK = os.path.join(HERE, 'persist', 'words.json')
_sent = set()


def _load():
    try:
        with open(BOOK) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {'next': 1, 'names': {'0': 'None'}}


def _index(poly, editor, text):
    with LOCK:
        book = _load()
        names = book['names']
        found = next((k for k, v in names.items() if v == text), None)
        if found is None:
            found = str(book['next'] if book['next'] <= LIMIT else 1)
            names[found] = text
            book['next'] = int(found) + 1
            try:
                with open(BOOK, 'w') as f:
                    json.dump(book, f)
            except OSError as ex:
                LOGGER.warning('Word list not saved: %s', ex)
        if text not in _sent:
            try:
                with open(os.path.join(HERE, 'profile.json')) as f:
                    profile = json.load(f)
                for item in profile['editors']:
                    if item['id'] == editor:
                        item['ranges'][0]['names'] = names
                        item['ranges'][0]['subset'] = '0-%d' % max(int(k) for k in names)
                poly.updateJsonProfile(profile, {'waitResponse': False})
                _sent.clear()
                _sent.update(names.values())
                # the eisy shows a number if the word arrives before the new list loads
                time.sleep(SETTLE)
            except Exception as ex:
                LOGGER.warning('Word list not sent: %s', ex)
        return int(found)


def show(node, driver, editor, text):
    # the eisy cuts long words and then its status list cannot be read by anything
    text = str(text or '').translate(LOOKALIKE).encode('utf-8')[:240].decode('utf-8', 'ignore')
    if not text:
        node.setDriver(driver, 0, uom=25, text='None', force=True)
        return
    node.setDriver(driver, _index(node.poly, editor, text), uom=25, text=text, force=True)
