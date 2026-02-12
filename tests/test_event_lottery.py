import tempfile
import unittest

from src.event_lottery import ScratchLotteryService


class ScratchLotteryServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.db_dir = tempfile.TemporaryDirectory()
        self.db_path = f"{self.db_dir.name}/event.db"
        self.service = ScratchLotteryService(self.db_path)

    def tearDown(self) -> None:
        self.db_dir.cleanup()

    def test_no_rank_overflow_under_many_entries(self):
        total = 2 + 3 + 50 + 5993
        for i in range(total):
            self.service.register_and_draw(name=f"참여자{i}", phone=f"010-0000-{i:04d}")

        status = self.service.get_rank_status()
        for row in status:
            self.assertEqual(row["remaining"], 0)
            self.assertEqual(row["awarded"], row["winner_limit"])

    def test_duplicate_phone_returns_same_result(self):
        first = self.service.register_and_draw(name="홍길동", phone="010-1234-5678")
        second = self.service.register_and_draw(name="홍길동", phone="010-1234-5678")

        self.assertEqual(first["participant_id"], second["participant_id"])
        self.assertEqual(first["rank"], second["rank"])
        self.assertFalse(second["is_new_entry"])


if __name__ == "__main__":
    unittest.main()
