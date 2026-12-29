import unittest
from rivalgui.adapter import NAMED_COLORS, parse_help, _norm_color


HELP = """usage: rivalcfg [-h]

SteelSeries Test Mouse Options:
  -s, --sensitivity1 SENSITIVITY1
                        Set sensitivity preset 1 (DPI) (from 90 to 5670, default: 1600)
  -p, --polling-rate POLLING_RATE
                        Set polling rate (Hz) (values: 125, 250, 500, 1000, default: 1000)
  --wheel-color WHEEL_LED_COLOR
                        Set the color of the wheel LED (e.g. red, #ff0000, ff0000, #f00, f00, default: #FFC800)
  -b, --buttons BUTTONS_MAPPING
                        Set the mapping of the buttons (default: buttons(button1=button1; button2=button2; layout=qwerty))
  --lcd-image LCD_IMAGE
                        Set the image shown on the LCD display (raw 128x32 1bpp bitmap, 512 bytes) (path of a 512 bytes binary file)
  -e, --rainbow-effect  Enable the rainbow effect
  --profile-slot ONBOARD_PROFILE_SLOT
                        Select the onboard profile slot (0-4) used by the onboard profile settings (from 0 to 4, default: 0)
  -r, --reset           Reset all settings to their factory default
  --firmware-version    Print the firmware version of the mouse and exit
  --print-profile       Print the onboard profile(s) of the mouse and exit
  --print-profile-json  Print the onboard profile(s) as JSON and exit
"""


class ParseHelpTest(unittest.TestCase):
    def test_sniff(self):
        name, settings, features = parse_help(HELP)
        self.assertEqual(name, "SteelSeries Test Mouse")
        by_flag = {s.flag: s for s in settings}
        self.assertNotIn("--reset", by_flag)
        self.assertNotIn("--firmware-version", by_flag)
        self.assertNotIn("--profile-slot", by_flag)
        self.assertEqual(by_flag["--sensitivity1"].kind, "range")
        self.assertEqual(by_flag["--sensitivity1"].minimum, 90)
        self.assertEqual(by_flag["--sensitivity1"].maximum, 5670)
        self.assertEqual(by_flag["--sensitivity1"].default, 1600)
        self.assertEqual(by_flag["--polling-rate"].kind, "choice")
        self.assertEqual(by_flag["--polling-rate"].choices, ["125", "250", "500", "1000"])
        self.assertEqual(by_flag["--polling-rate"].default, "1000")
        self.assertEqual(by_flag["--wheel-color"].kind, "color")
        self.assertEqual(by_flag["--wheel-color"].default, "#ffc800")
        self.assertEqual(by_flag["--buttons"].kind, "buttons")
        self.assertTrue(by_flag["--buttons"].default.startswith("buttons("))
        self.assertEqual(by_flag["--lcd-image"].kind, "canvas")
        self.assertEqual(by_flag["--lcd-image"].length, 512)
        self.assertEqual(by_flag["--rainbow-effect"].kind, "bool")
        self.assertTrue(features["firmware"])
        self.assertTrue(features["print_profile_json"])

    def test_named_colors(self):
        self.assertEqual(_norm_color("red"), "#ff0000")
        self.assertEqual(_norm_color("#ABC"), "#abc")
        self.assertEqual(_norm_color("00ff00"), "#00ff00")
        self.assertIsNone(_norm_color("off"))


if __name__ == "__main__":
    unittest.main()


class ProfileTest(unittest.TestCase):
    def test_profiles_parse(self):
        import json
        from rivalgui.adapter import RivalcfgClient

        payload = {
            "slots": [
                {"slot": 0, "name": "Default", "values": {"cpi1": 1400, "wheel_led_color": "#FC4C02"}},
                {"slot": 1, "error": "unable to read"},
            ],
            "cli_options": {"cpi1": "--cpi1", "wheel_led_color": "--wheel-color"},
            "binary_fields": [],
        }

        class FakeClient(RivalcfgClient):
            def _run(self, args, extra_env=None):
                return json.dumps(payload)

        client = FakeClient(command=["fake"])
        data = client.profiles()
        self.assertEqual(data["slots"][0]["name"], "Default")
        self.assertEqual(data["cli_options"]["cpi1"], "--cpi1")

    def test_value_for_canvas_and_ranges(self):
        from rivalgui.app import _value_for
        from rivalgui.adapter import Setting
        from rivalgui import canvas

        setting = Setting(flag="--lcd-image", label="Lcd image", kind="canvas", profile_field="lcd_image")
        img = _value_for(setting, {"lcd_image": __import__("base64").b64encode(bytes(512)).decode()})
        self.assertIsInstance(img, canvas.Image.Image)
        range_setting = Setting(flag="--cpi1", label="Cpi1", kind="range", profile_field="cpi1")
        self.assertEqual(_value_for(range_setting, {"cpi1": 1400}), 1400)
