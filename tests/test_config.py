import unittest
import sys
sys.path.insert(0, "E:\\工作\\AI报关系统")


class TestConfig(unittest.TestCase):
    def test_config_has_required_fields(self):
        from email_monitor import config
        self.assertTrue(hasattr(config, 'IMAP_SERVER'))
        self.assertTrue(hasattr(config, 'IMAP_PORT'))
        self.assertTrue(hasattr(config, 'EMAIL'))
        self.assertTrue(hasattr(config, 'PASSWORD'))
        self.assertTrue(hasattr(config, 'DOWNLOAD_DIR'))
        self.assertTrue(hasattr(config, 'POLL_INTERVAL'))

    def test_imap_port_is_integer(self):
        from email_monitor import config
        self.assertIsInstance(config.IMAP_PORT, int)
        self.assertEqual(config.IMAP_PORT, 993)

    def test_poll_interval_is_60(self):
        from email_monitor import config
        self.assertEqual(config.POLL_INTERVAL, 60)


if __name__ == '__main__':
    unittest.main()
