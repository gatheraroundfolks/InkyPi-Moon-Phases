# InkyPi-Moon-Phase

*Moon Phase* is a plugin for [InkyPi](https://github.com/fatihak/InkyPi) that shows the current moon phase, illumination, lunar age, a 7-phase strip and the next full/new moon.

## Screenshot

_Add a photo or screenshot of the plugin running on your display here (e.g. `example.png`)._

## Installation

Install the plugin with the InkyPi CLI, providing the plugin ID and this repository's URL:

```
inkypi plugin install moon_phase https://github.com/gatheraroundfolks/InkyPi-Moon-Phases
```

Then restart InkyPi if it does not pick the plugin up automatically:

```
sudo systemctl restart inkypi.service
```

To remove it later: `inkypi plugin uninstall moon_phase`

## Data source / API keys

- **Default: calculated on the device.** Uses standard astronomical formulas (Meeus). No internet, no API key, no limits. Phase times are accurate to roughly +/- 2 hours.
- **Optional: US Naval Observatory API** ([docs](https://aa.usno.navy.mil/data/api)). Free, no key required. Select it in the plugin settings to use official New/Full Moon times; if the request fails the plugin falls back to the calculated values.

## Settings

- **Hemisphere**: northern (lit side grows on the right) or southern (left).
- **Data source**: calculated or USNO.
- The standard InkyPi style settings (colours, margins, frame) are available too.

Dates use the timezone set in InkyPi's device settings.

## Status

Work in progress / actively maintained by the author.

## License

MIT
