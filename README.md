# Snow Watch

NEW in 1.1: Now supports UD Mobile and Alexa direct alerts (requires the [Alexa Devices plugin](https://github.com/macjeff/alexa-devices-eisy)).

Know when snow is coming: a 7-day snow forecast and winter weather alerts for your actual street address, on your eisy and ready for your programs. No account and no key.

![Snow Watch nodes on the eisy](snow-watch.png)

- Enter your street address so the forecast is for your house, or just a ZIP code
- A node for each of the next 7 days: No Snow, Light Snow, Snow, Heavy Snow or Snow Possible, with expected inches and chance of precipitation
- Up to 3 winter alerts: winter storm, ice storm, blizzard, advisories and extreme cold, with what to do, the area and the text of the alert. Special Weather Statements appear only when they are about snow or ice
- Alerts cover your whole county, or only the spot at your address or ZIP code if you choose
- Snow depth on the ground, and the largest new snowfall reported near you in the last 24 and 48 hours
- Alerts clear by themselves when they end

Program ideas: get a message when tomorrow's forecast is Snow or Heavy Snow, or when a winter alert starts.

Good to know: United States only (snow depth: the lower 48). Official snow amounts usually cover the first few days; later days show Snow Possible. It checks every 30 minutes and can stop working without notice, so do not rely on it as your only warning. A street address is looked up with the free US Census Bureau service, and a ZIP code with the free zippopotam.us service, to find your map position. Data: National Weather Service, NOAA National Snow Analysis, and Local Storm Reports through the Iowa Environmental Mesonet. Not affiliated with NOAA or Iowa State University.

## Phone alerts (UD Mobile)

Supports direct UD Mobile alerts, with no program to write: winter alerts from the National Weather Service for your area, and snow on the ground. Off until you turn them on.

1. On your phone, install the UD Mobile app, sign in to this eisy and allow notifications.
2. In this plugin's Configuration, add a custom parameter named `phone_alerts` with the value `yes`, and Save.
3. Optional: to alert one UD Mobile group only, add `alert_group` with the group's name exactly as UD Mobile shows it.
4. Optional: add `alert_skip` with the alerts you do not want, separated by commas: alert, ground.
5. Reload the eisy page, open the Snow Watch Controller node and press **Send Test Alert**.

## Alexa alerts

Supports Alexa alerts (requires the Alexa Devices plugin): your Echo or speaker group says the same alerts. Off until you turn them on.

1. Install **Alexa Devices**, version 2.2 or newer, from the eisy plugin store, and sign it in to Amazon. Page: https://github.com/macjeff/alexa-devices-eisy Forum: https://forum.universal-devices.com/topic/47873-alexa-devices-21-speaks-for-other-plugins/
2. In this plugin's Configuration, add `alexa_alerts` with the value `yes`, and Save.
3. Choose the Echo or speaker group: which Echo or speaker group speaks. Leave it empty and every Echo speaks. To use one, type its **name** (for example `Kitchen`) or its **number** (for example `5`). Capitals, spaces and apostrophes do not matter: `Jeffs office` finds Jeff's office. Names need Alexa Devices 2.2 or newer. See "Pick which Echo speaks" below for how to find the name and the number.
4. Optional: `alexa_message` for your own wording, with {what} where the alert goes. Start it with `[announce]` for a chime.
5. Press **Send Test Alert**. The Echo says it within a few seconds.

### Pick which Echo speaks

By default every Echo speaks. To use just one:

1. In eisy-ui, open the **Alexa Devices** plugin and click its **Announcements** node.
2. Press **Set Target**. The list shows every Echo and speaker group with its number, like **Kitchen (5)** or **Jeffs office (11)**. Do not choose one; just read it and close the list.
3. Open this plugin's **Configuration** page, add the setting **alexa_device**, and type the name (`Kitchen`) or the number (`5`). Press **Save**.
4. Press **Send Test Alert** on this plugin's controller node and listen. The Echo you picked should speak.

Good to know:
- A name or a number both work. Names are easier to read; numbers are shorter.
- If two Echos have similar names, type the whole name. A name that fits two Echos is refused, and the log says so.
- If the name matches no Echo, nothing is spoken and the log says "no Echo called ...". Check the spelling against the Set Target list.
- Speaker groups work too, so one group can reach many Echos.
- If you ever delete and reinstall Alexa Devices, names keep working, but numbers might change. Check the Set Target list again.
- To pick the Echo for one message only, start `alexa_message` with `[device Kitchen]` or `[device 5]`. Start it with `[announce]` for the announcement chime. You can use both: `[device Kitchen] [announce] Heads up. {what}`.

`alert_skip` applies to both. Alerts are checked once a minute, starting a few minutes after the plugin starts. They are extra notice only.

## Plugin notices

The messages this plugin shows on its own page about a problem (a failed sign-in, a lost connection and the like) can also alert you. Each is a separate setting, off until you add it: add a custom parameter named `Alert on plugin problem to UD Mobile` with the value `yes`, and/or one named `Alert on plugin problem to Alexa` with the value `yes`, then Save. Optional: `notice_group` sends the UD Mobile ones to another group than `alert_group`. Each problem is sent once, when it first appears. Alexa speaks on the Echo or speaker group set in `alexa_device` (empty is every Echo) and needs the Alexa Devices plugin.

## Changelog

1.1.3 - December 30, 2026
- The Echo for Alexa alerts can be chosen by its name (for example Kitchen) or its number. The Alexa instructions are rewritten step by step. Names need Alexa Devices 2.2 or newer.

### 1.1.0 - December 27, 2026

- New: direct UD Mobile alerts and Alexa alerts, off until you turn them on
- New: Send Test Alert command on the controller node

1.0.2 - December 27, 2026
- A message on the plugin page asks you to type in your street address and goes away when you do. The address box is now added for people who update.

1.0.1 - December 27, 2026
- New address setting: use your actual street address instead of only a ZIP code.

1.0.0 - December 25, 2026
- First store release.

FULLY COMPATIBLE WITH NEW EISY PLUGINS.
