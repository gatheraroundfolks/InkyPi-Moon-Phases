import json
import logging
import urllib.request
from datetime import datetime, timezone, timedelta

import pytz
from markupsafe import Markup

from plugins.base_plugin.base_plugin import BasePlugin
import importlib.util
import os

# Load the sibling helper by path (InkyPi loads plugins dynamically, so relative imports are unreliable)
_spec = importlib.util.spec_from_file_location("moon_calc", os.path.join(os.path.dirname(__file__), "moon_calc.py"))
mc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mc)

logger = logging.getLogger(__name__)

USNO_URL = "https://aa.usno.navy.mil/api/moon/phases/date?date={date}&nump=8"


def _fmt_day(dt):
    return f"{dt.strftime('%b')} {dt.day}"


class MoonPhase(BasePlugin):
    def generate_settings_template(self):
        template_params = super().generate_settings_template()
        template_params["style_settings"] = True
        return template_params

    def generate_image(self, settings, device_config):
        dimensions = device_config.get_resolution()
        if device_config.get_config("orientation") == "vertical":
            dimensions = dimensions[::-1]

        tz_name = device_config.get_config("timezone", default="UTC")
        try:
            tz = pytz.timezone(tz_name)
        except Exception:
            tz = pytz.UTC

        hemisphere = settings.get("hemisphere", "north")
        source = settings.get("dataSource", "calculated")

        now_utc = datetime.now(timezone.utc)
        state = mc.moon_state(now_utc)
        strip = mc.lunar_strip(now_utc)
        upcoming = mc.next_primary_phases(now_utc)

        # Optional: replace calculated New/Full Moon times with USNO's official ones
        if source == "usno":
            try:
                official = self._usno_phases(now_utc)
                for name, when in official.items():
                    if name in upcoming:
                        upcoming[name] = when
            except Exception as e:  # network down, API change, ... -> keep calculated values
                logger.warning("USNO lookup failed, using calculated phases: %s", e)

        local = lambda d: d.astimezone(tz)
        today_local = local(now_utc)

        columns = []
        for item in strip:
            when = today_local if item["today"] else local(item["when"])
            columns.append({
                "label": item["name"],
                "date": _fmt_day(when),
                "today": item["today"],
                "svg": Markup(mc.moon_svg(item["elongation"], 100, hemisphere)),
            })

        # "Next phase" = the next of the 8 named phases after the current one
        next_idx = (state["phase_index"] + 1) % 8
        next_name, next_centre = mc.PHASES[next_idx]
        next_t = mc.next_event(state["jd"], next_centre)
        next_phase_date = _fmt_day(local(mc.from_jd(next_t))) if next_t else ""

        template_params = {
            "phase_name": state["phase_name"],
            "illumination": f"{state['illumination'] * 100:.1f}%",
            "age": f"{state['age']:.1f}",
            "columns": columns,
            "next_phase_name": next_name,
            "next_phase_date": next_phase_date,
            "next_full": _fmt_day(local(upcoming["Full Moon"])),
            "next_new": _fmt_day(local(upcoming["New Moon"])),
            "plugin_settings": settings,
        }

        image = self.render_image(dimensions, "moon_phase.html", "moon_phase.css", template_params)
        if not image:
            raise RuntimeError("Failed to render the Moon Phase image, please check the logs.")
        return image

    @staticmethod
    def _usno_phases(now_utc):
        """Next primary phases from the US Naval Observatory API (free, no key, UT times)."""
        url = USNO_URL.format(date=now_utc.strftime("%Y-%m-%d"))
        req = urllib.request.Request(url, headers={"User-Agent": "InkyPi-MoonPhase"})
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode())
        out = {}
        for p in data.get("phasedata", []):
            name = p["phase"]
            when = datetime(p["year"], p["month"], p["day"],
                            int(p["time"][:2]), int(p["time"][3:5]), tzinfo=timezone.utc)
            if when > now_utc and name not in out:
                out[name] = when
        return out
