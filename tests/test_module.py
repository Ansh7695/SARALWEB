"""Unit tests for PersistentPriorityQueue core operations."""

import os
import shutil
import tempfile
import unittest

from module import (
    JSONFileStorage,
    PersistentPriorityQueue,
    SQLiteFileStorage,
)


class BasePriorityQueueTest(unittest.TestCase):
    """Base test suite verifying all 7 core priority queue operations."""

    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.db_path = os.path.join(self.temp_dir, "test_pq.db")
        self.pq = PersistentPriorityQueue(db_path=self.db_path)

    def tearDown(self):
        self.pq.close()
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_is_empty_on_initialization(self):
        self.assertTrue(self.pq.is_empty())
        self.assertEqual(len(self.pq), 0)

    def test_insert_and_is_empty(self):
        self.pq.insert("task_1", priority=10, data={"payload": "data1"})
        self.assertFalse(self.pq.is_empty())
        self.assertEqual(len(self.pq), 1)

    def test_peek_min_and_max(self):
        self.pq.insert("low", priority=100, data="low_priority")
        self.pq.insert("high", priority=5, data="high_priority")
        self.pq.insert("med", priority=50, data="med_priority")

        # Peek min should return high priority item (priority 5)
        min_item = self.pq.peek(mode="min")
        self.assertIsNotNone(min_item)
        self.assertEqual(min_item[0], "high")
        self.assertEqual(min_item[1], 5)

        # Peek max should return low priority item (priority 100)
        max_item = self.pq.peek(mode="max")
        self.assertIsNotNone(max_item)
        self.assertEqual(max_item[0], "low")
        self.assertEqual(max_item[1], 100)

        # Ensure peek did not remove items
        self.assertEqual(len(self.pq), 3)

    def test_extract_min_ordering(self):
        items = [
            ("t1", 30),
            ("t2", 10),
            ("t3", 50),
            ("t4", 5),
            ("t5", 20),
        ]
        for item_id, prio in items:
            self.pq.insert(item_id, prio)

        extracted = []
        while not self.pq.is_empty():
            item = self.pq.extract_min()
            self.assertIsNotNone(item)
            extracted.append(item[0])

        self.assertEqual(extracted, ["t4", "t2", "t5", "t1", "t3"])
        self.assertTrue(self.pq.is_empty())

    def test_extract_max_ordering(self):
        items = [
            ("t1", 30),
            ("t2", 10),
            ("t3", 50),
            ("t4", 5),
            ("t5", 20),
        ]
        for item_id, prio in items:
            self.pq.insert(item_id, prio)

        extracted = []
        while not self.pq.is_empty():
            item = self.pq.extract_max()
            self.assertIsNotNone(item)
            extracted.append(item[0])

        self.assertEqual(extracted, ["t3", "t1", "t5", "t2", "t4"])
        self.assertTrue(self.pq.is_empty())

    def test_update_priority_and_payload(self):
        self.pq.insert("job1", priority=50, data="v1")
        self.pq.insert("job2", priority=20, data="v2")

        # Prior to update, extract_min is job2
        self.assertEqual(self.pq.peek_min()[0], "job2")

        # Promote job1 priority from 50 to 5 (highest priority)
        success = self.pq.update("job1", priority=5, data="v1_updated")
        self.assertTrue(success)

        # Now job1 should be minimum
        min_item = self.pq.peek_min()
        self.assertEqual(min_item[0], "job1")
        self.assertEqual(min_item[1], 5)
        self.assertEqual(min_item[2], "v1_updated")

        # Demote job1 priority from 5 to 100 (lowest priority)
        self.pq.update("job1", priority=100)
        self.assertEqual(self.pq.peek_max()[0], "job1")

    def test_delete_operation(self):
        self.pq.insert("a", 10)
        self.pq.insert("b", 20)
        self.pq.insert("c", 30)

        # Delete middle element 'b'
        deleted = self.pq.delete("b")
        self.assertTrue(deleted)
        self.assertEqual(len(self.pq), 2)
        self.assertNotIn("b", self.pq)

        # Deleting non-existent element returns False
        self.assertFalse(self.pq.delete("non_existent"))

        # Extract remaining
        self.assertEqual(self.pq.extract_min()[0], "a")
        self.assertEqual(self.pq.extract_min()[0], "c")
        self.assertTrue(self.pq.is_empty())

    def test_empty_queue_extract_and_peek(self):
        self.assertIsNone(self.pq.extract_min())
        self.assertIsNone(self.pq.extract_max())
        self.assertIsNone(self.pq.peek_min())
        self.assertIsNone(self.pq.peek_max())

    def test_json_storage_backend(self):
        json_path = os.path.join(self.temp_dir, "test_pq.json")
        json_pq = PersistentPriorityQueue(storage_type="json", db_path=json_path)

        json_pq.insert("j1", priority=15, data="json_data")
        json_pq.insert("j2", priority=5)

        self.assertEqual(json_pq.peek_min()[0], "j2")
        self.assertEqual(json_pq.extract_max()[0], "j1")

        json_pq.close()


if __name__ == "__main__":
    unittest.main()
