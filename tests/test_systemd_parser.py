import unittest

from okboot.analyzers.systemd import merge_critical_chain, parse_blame, parse_critical_chain, parse_duration_ms, parse_systemd_time


class SystemdParserTest(unittest.TestCase):
    def test_duration_parser_handles_mixed_units(self):
        self.assertEqual(parse_duration_ms("850ms"), 850)
        self.assertEqual(parse_duration_ms("2.100s"), 2100)
        self.assertEqual(parse_duration_ms("1min 2.500s"), 62500)

    def test_blame_and_critical_chain_are_merged(self):
        blame = "5.200s NetworkManager-wait-online.service\n850ms cups.service\n"
        critical = "└─NetworkManager-wait-online.service @2.000s +5.200s\n"
        services = merge_critical_chain(parse_blame(blame), parse_critical_chain(critical))
        wait = next(item for item in services if item.name == "NetworkManager-wait-online.service")
        self.assertTrue(wait.critical_chain)
        self.assertEqual(wait.critical_at_ms, 2000)
        self.assertEqual(wait.duration_ms, 5200)

    def test_systemd_time_parser(self):
        text = "Startup finished in 3.1s (kernel) + 6.2s (userspace) = 9.3s graphical.target reached after 6.0s in userspace."
        timing = parse_systemd_time(text)
        self.assertEqual(timing.total_ms, 9300)
        self.assertEqual(timing.userspace_ms, 6200)
        self.assertEqual(timing.graphical_reached_ms, 6000)

    def test_systemd_time_excludes_firmware_and_loader(self):
        text = "Startup finished in 7.0s (firmware) + 2.0s (loader) + 3.0s (kernel) + 8.0s (userspace) = 20.0s"
        timing = parse_systemd_time(text)
        self.assertEqual(timing.total_ms, 11000)


if __name__ == "__main__":
    unittest.main()
