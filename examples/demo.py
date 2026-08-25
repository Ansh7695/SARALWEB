"""
Example script demonstrating persistent priority queue usage.
"""

import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from module import PersistentPriorityQueue


def run_demo():
    db_file = "demo_queue.db"
    if os.path.exists(db_file):
        os.remove(db_file)

    print("--- Persistent Priority Queue Demo ---")

    # 1. Initialize queue
    pq = PersistentPriorityQueue(db_path=db_file)
    print(f"Initial queue empty: {pq.is_empty()}")

    # 2. Insert items
    items = [
        ("task_email", 50, "Send weekly email"),
        ("task_alert", 1, "Database security patch"),
        ("task_resize", 30, "Generate image thumbnails"),
        ("task_backup", 90, "Nightly data backup"),
    ]

    for item_id, priority, payload in items:
        pq.insert(item_id, priority=priority, data=payload)
        print(f"Inserted: {item_id} (priority={priority})")

    print(f"Queue size: {len(pq)}")

    # 3. Peek operations
    print(f"Min priority item: {pq.peek_min()}")
    print(f"Max priority item: {pq.peek_max()}")

    # 4. Update item priority
    print("Updating task_backup priority from 90 to 2...")
    pq.update("task_backup", priority=2)

    # 5. Delete an item
    print("Deleting task_resize...")
    pq.delete("task_resize")

    # 6. Simulate restart
    pq.close()
    print("Simulating restart by reloading from disk...")
    pq_reloaded = PersistentPriorityQueue(db_path=db_file)

    # 7. Extract remaining items in priority order
    print("Extracting items in priority order:")
    while not pq_reloaded.is_empty():
        item = pq_reloaded.extract_min()
        print(f"Extracted: {item[0]} (priority={item[1]}, data='{item[2]}')")

    pq_reloaded.close()

    if os.path.exists(db_file):
        os.remove(db_file)

    print("Demo completed successfully.")


if __name__ == "__main__":
    run_demo()
