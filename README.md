# Snow Watch

NEW in 1.1: Now supports UD Mobile and Alexa direct alerts (requires the [Alexa Devices plugin](https://github.com/macjeff/alexa-devices-eisy)).

Shows the snow forecast, new snow, snow depth and winter alerts for your address or ZIP code.

**Area covered:** Alerts cover your whole county (**area** = county, the default). To get only alerts for the spot your address or ZIP code points to, set **area** to zip. Snow totals are those reported within **report_miles** of your address or ZIP code.

### Set it up
1. Type your street address in **address** (for example 100 Main St, Springfield, IL), or just your 5 digit ZIP code in **zip_code**.
2. Press **Save Changes**, then wait a minute.

No account or key is needed.

### What you will see
- **Snow Now**: snow depth on the ground, new snow in the last 24 and 48 hours, and the forecast total for the next 3 days.
- **Snow Today, Snow Tomorrow, Snow Day 3 to 7**: No Snow, Light Snow, Snow, Heavy Snow or Snow Possible, with inches, weekday and chance of precipitation.
- **Winter Alert 1 to 3**: winter storm, ice storm, blizzard and advisory alerts, with headline, what to do, area and the full text in Details 1 to 6. Special Weather Statements appear only when they are about snow or ice.

**Days 4 to 7** often have no official snow amount yet, so they show **Snow Possible** and the chance of precipitation.
**New snow** is the largest amount reported near you, so it can be 0 until someone reports.
**Snow depth** is a daily NOAA estimate.

### Buttons on the controller
- **Update Now**: check again right away. It checks by itself every 30 minutes.
- **Restart Plugin**: restarts the plugin if it stops updating.

### Make alert programs
- **If** Winter Alert 1 Status is not No Winter Alert, **Then** send your notification.
- **If** Snow Tomorrow Status is Snow or Heavy Snow, **Then** send your notification.

### Settings
- **address**: your U.S. street address with town and state. It is used instead of the ZIP code, so results are for your house. It is sent to the free US Census Bureau lookup to find the map position, and stays in your plugin settings. If it is not found, the ZIP code is used. Fill in both address and zip_code: the address is used, and the ZIP code is the backup.
- **zip_code**: your U.S. ZIP code. It is sent once to the free zippopotam.us service to find your map position.
- **report_miles**: how far to look for measured snowfall reports. Default 25.
- **latitude**, **longitude**: optional. Fill both to use an exact spot.
- **area**: zip shows only alerts for the spot your address or ZIP code points to. county (default) shows alerts anywhere in your county, which includes that spot. both means your spot and the whole county, the same list as county.
- **full_text_on_dashboard**: yes (default) puts the whole text of each winter alert on the page of this plugin. no leaves the page clear. An alert and its text are removed on their own when the alert ends.
- **states**: optional, such as VA,MD,DC. Blank uses your state and the ones next to it.

United States only (snow depth: the lower 48).

Data: National Weather Service forecast (api.weather.gov), NOAA National Snow Analysis (depth, an estimate updated during the day) and Local Storm Reports read through the Iowa Environmental Mesonet. Official snow amounts cover about the first 3 days; later days show Snow Possible. United States only (depth: the lower 48). Not affiliated with NOAA or Iowa State University.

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

## Changelog

1.1.4 - January 1, 2027
- Waits about 2 hours of failed refreshes before warning that a data source cannot be read (it was about 15 minutes), because the weather services are often slow for a while.

1.1.3 - December 30, 2026
- The Echo for Alexa alerts can be chosen by its name (for example Kitchen) or its number. The Alexa instructions are rewritten step by step. Names need Alexa Devices 2.2 or newer.

## Plugin notices

The messages this plugin shows on its own page about a problem (a failed sign-in, a lost connection and the like) can also alert you. Each is a separate setting, off until you add it: add a custom parameter named `Alert on plugin problem to UD Mobile` with the value `yes`, and/or one named `Alert on plugin problem to Alexa` with the value `yes`, then Save. Optional: `notice_group` sends the UD Mobile ones to another group than `alert_group`. Each problem is sent once, when it first appears. Alexa speaks on the Echo or speaker group set in `alexa_device` (empty is every Echo) and needs the Alexa Devices plugin.
