"""Integration tests for persistence recovery and thread safety."""

import os
import shutil
import tempfile
import threading
import unittest

from module import PersistentPriorityQueue


class PersistenceRecoveryTest(unittest.TestCase):
    """Tests verifying state recovery across restarts and multi-threaded durability."""

    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.db_path = os.path.join(self.temp_dir, "persistent_pq.db")

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_state_persisted_across_restarts(self):
        # 1. Initialize queue and populate with items
        pq1 = PersistentPriorityQueue(db_path=self.db_path)
        pq1.insert("task_alpha", priority=42.5, data={"type": "email"})
        pq1.insert("task_beta", priority=1.0, data={"type": "alert"})
        pq1.insert("task_gamma", priority=100.0, data={"type": "report"})

        # Update an item
        pq1.update("task_alpha", priority=0.5)  # Make alpha highest priority
        pq1.close()

        # 2. Re-open queue from the exact same storage file (simulating process restart)
        pq2 = PersistentPriorityQueue(db_path=self.db_path)
        self.assertEqual(len(pq2), 3)

        # Alpha should now be min priority (0.5)
        min_item = pq2.extract_min()
        self.assertEqual(min_item[0], "task_alpha")
        self.assertEqual(min_item[1], 0.5)

        # Beta should be next (1.0)
        min_item_2 = pq2.extract_min()
        self.assertEqual(min_item_2[0], "task_beta")

        # Gamma should be max (100.0)
        max_item = pq2.extract_max()
        self.assertEqual(max_item[0], "task_gamma")

        self.assertTrue(pq2.is_empty())
        pq2.close()

    def test_delete_persistence(self):
        pq1 = PersistentPriorityQueue(db_path=self.db_path)
        pq1.insert("item1", 10)
        pq1.insert("item2", 20)
        pq1.delete("item1")
        pq1.close()

        # Reopen and check item1 is gone
        pq2 = PersistentPriorityQueue(db_path=self.db_path)
        self.assertEqual(len(pq2), 1)
        self.assertEqual(pq2.peek_min()[0], "item2")
        pq2.close()

    def test_concurrent_access_safety(self):
        pq = PersistentPriorityQueue(db_path=self.db_path)
        num_threads = 5
        items_per_thread = 50

        def worker(thread_id: int):
            for i in range(items_per_thread):
                item_id = f"t{thread_id}_item{i}"
                priority = thread_id * 100 + i
                pq.insert(item_id, priority, data=f"data_{item_id}")

        threads = [
            threading.Thread(target=worker, args=(t,)) for t in range(num_threads)
        ]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        self.assertEqual(len(pq), num_threads * items_per_thread)
        pq.close()

        # Reload to verify database consistency after concurrent writes
        pq_reloaded = PersistentPriorityQueue(db_path=self.db_path)
        self.assertEqual(len(pq_reloaded), num_threads * items_per_thread)
        pq_reloaded.close()


if __name__ == "__main__":
    unittest.main()
