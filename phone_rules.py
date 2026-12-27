"""Which node values send a phone or Alexa alert."""
TITLE = 'Snow Watch'
QUIET = ('alert:', 'ground:')
TEXT = {'alert:': 'GV2'}
# (nodedef, driver, label, bad values or 'count' or 'new', words, good values)
RULES = [
    ('alert', 'ST', 'alert:', set(range(1, 12)), {1: 'Winter Storm Warning', 2: 'Winter Storm Watch', 3: 'Winter Weather Advisory', 4: 'Ice Storm Warning', 5: 'Blizzard Warning', 6: 'Snow Squall Warning', 7: 'freezing rain or fog', 8: 'lake effect snow', 9: 'winter weather statement', 10: 'extreme cold', 11: 'winter alert'}, (0,)),
    ('now', 'ST', 'ground:', {1}, {1: 'snow on the ground'}, (0,)),
]
