"""
Persistent Priority Queue implementation supporting core queue operations with disk and database storage.
"""

from dataclasses import dataclass, field
import json
import os
import sqlite3
import threading
import time
from typing import Any, Dict, List, Optional, Tuple, Union


@dataclass
class QueueItem:
    """Represents a single entry in the priority queue."""

    item_id: Union[str, int]
    priority: float
    data: Any = None
    created_at: float = field(default_factory=time.time)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "item_id": self.item_id,
            "priority": self.priority,
            "data": self.data,
            "created_at": self.created_at,
        }

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "QueueItem":
        return cls(
            item_id=d["item_id"],
            priority=float(d["priority"]),
            data=d.get("data"),
            created_at=float(d.get("created_at", time.time())),
        )


class BaseStorageBackend:
    """Base interface for storage options."""

    def save_item(self, item: QueueItem) -> None:
        raise NotImplementedError

    def delete_item(self, item_id: Union[str, int]) -> None:
        raise NotImplementedError

    def update_item(self, item: QueueItem) -> None:
        raise NotImplementedError

    def load_all(self) -> List[QueueItem]:
        raise NotImplementedError

    def clear(self) -> None:
        raise NotImplementedError

    def close(self) -> None:
        pass


class SQLiteFileStorage(BaseStorageBackend):
    """Saves priority queue data to a local SQLite database file."""

    def __init__(self, db_filepath: str = "priority_queue.db"):
        self.db_filepath = os.path.abspath(db_filepath)
        parent_dir = os.path.dirname(self.db_filepath)
        if parent_dir and not os.path.exists(parent_dir):
            os.makedirs(parent_dir, exist_ok=True)

        self._conn = sqlite3.connect(self.db_filepath, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_db()

    def _init_db(self) -> None:
        with self._conn:
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS priority_queue (
                    item_id TEXT PRIMARY KEY,
                    priority REAL NOT NULL,
                    data TEXT,
                    created_at REAL NOT NULL
                )
                """
            )
            self._conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_priority ON priority_queue(priority);"
            )

    def save_item(self, item: QueueItem) -> None:
        serialized_data = json.dumps(item.data) if item.data is not None else None
        with self._conn:
            self._conn.execute(
                """
                INSERT INTO priority_queue (item_id, priority, data, created_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(item_id) DO UPDATE SET
                    priority=excluded.priority,
                    data=excluded.data,
                    created_at=excluded.created_at
                """,
                (str(item.item_id), item.priority, serialized_data, item.created_at),
            )

    def delete_item(self, item_id: Union[str, int]) -> None:
        with self._conn:
            self._conn.execute(
                "DELETE FROM priority_queue WHERE item_id = ?", (str(item_id),)
            )

    def update_item(self, item: QueueItem) -> None:
        self.save_item(item)

    def load_all(self) -> List[QueueItem]:
        cursor = self._conn.cursor()
        cursor.execute("SELECT item_id, priority, data, created_at FROM priority_queue")
        rows = cursor.fetchall()
        items = []
        for row in rows:
            raw_data = row["data"]
            data = json.loads(raw_data) if raw_data is not None else None
            raw_id = row["item_id"]
            item_id = int(raw_id) if raw_id.isdigit() else raw_id
            items.append(
                QueueItem(
                    item_id=item_id,
                    priority=float(row["priority"]),
                    data=data,
                    created_at=float(row["created_at"]),
                )
            )
        return items

    def clear(self) -> None:
        with self._conn:
            self._conn.execute("DELETE FROM priority_queue")

    def close(self) -> None:
        self._conn.close()


class JSONFileStorage(BaseStorageBackend):
    """Saves priority queue data to a JSON file."""

    def __init__(self, filepath: str = "priority_queue.json"):
        self.filepath = os.path.abspath(filepath)
        parent_dir = os.path.dirname(self.filepath)
        if parent_dir and not os.path.exists(parent_dir):
            os.makedirs(parent_dir, exist_ok=True)
        if not os.path.exists(self.filepath):
            self._save_all({})

    def _load_dict(self) -> Dict[str, Dict[str, Any]]:
        if not os.path.exists(self.filepath):
            return {}
        try:
            with open(self.filepath, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, OSError):
            return {}

    def _save_all(self, data_dict: Dict[str, Dict[str, Any]]) -> None:
        tmp_filepath = f"{self.filepath}.tmp"
        with open(tmp_filepath, "w", encoding="utf-8") as f:
            json.dump(data_dict, f, indent=2)
        os.replace(tmp_filepath, self.filepath)

    def save_item(self, item: QueueItem) -> None:
        data_dict = self._load_dict()
        data_dict[str(item.item_id)] = item.to_dict()
        self._save_all(data_dict)

    def delete_item(self, item_id: Union[str, int]) -> None:
        data_dict = self._load_dict()
        str_id = str(item_id)
        if str_id in data_dict:
            del data_dict[str_id]
            self._save_all(data_dict)

    def update_item(self, item: QueueItem) -> None:
        self.save_item(item)

    def load_all(self) -> List[QueueItem]:
        data_dict = self._load_dict()
        items = []
        for str_id, d in data_dict.items():
            item_id = int(str_id) if str_id.isdigit() else str_id
            d["item_id"] = item_id
            items.append(QueueItem.from_dict(d))
        return items

    def clear(self) -> None:
        self._save_all({})


class PostgreSQLStorage(BaseStorageBackend):
    """Saves priority queue data to a PostgreSQL database table."""

    def __init__(self, connection_string: str, table_name: str = "priority_queue"):
        try:
            import psycopg2
        except ImportError:
            raise ImportError(
                "psycopg2 is required for PostgreSQL. Install via `pip install psycopg2-binary`."
            )

        self.table_name = table_name
        self.connection_string = connection_string
        self._conn = psycopg2.connect(connection_string)
        self._conn.autocommit = True
        self._init_db()

    def _init_db(self) -> None:
        with self._conn.cursor() as cur:
            cur.execute(
                f"""
                CREATE TABLE IF NOT EXISTS {self.table_name} (
                    item_id VARCHAR(255) PRIMARY KEY,
                    priority DOUBLE PRECISION NOT NULL,
                    data TEXT,
                    created_at DOUBLE PRECISION NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_{self.table_name}_priority ON {self.table_name}(priority);
                """
            )

    def save_item(self, item: QueueItem) -> None:
        serialized_data = json.dumps(item.data) if item.data is not None else None
        with self._conn.cursor() as cur:
            cur.execute(
                f"""
                INSERT INTO {self.table_name} (item_id, priority, data, created_at)
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (item_id) DO UPDATE SET
                    priority = EXCLUDED.priority,
                    data = EXCLUDED.data,
                    created_at = EXCLUDED.created_at;
                """,
                (str(item.item_id), item.priority, serialized_data, item.created_at),
            )

    def delete_item(self, item_id: Union[str, int]) -> None:
        with self._conn.cursor() as cur:
            cur.execute(
                f"DELETE FROM {self.table_name} WHERE item_id = %s;", (str(item_id),)
            )

    def update_item(self, item: QueueItem) -> None:
        self.save_item(item)

    def load_all(self) -> List[QueueItem]:
        with self._conn.cursor() as cur:
            cur.execute(
                f"SELECT item_id, priority, data, created_at FROM {self.table_name};"
            )
            rows = cur.fetchall()
            items = []
            for row in rows:
                raw_id, priority, raw_data, created_at = row
                data = json.loads(raw_data) if raw_data is not None else None
                item_id = int(raw_id) if str(raw_id).isdigit() else raw_id
                items.append(
                    QueueItem(
                        item_id=item_id,
                        priority=float(priority),
                        data=data,
                        created_at=float(created_at),
                    )
                )
            return items

    def clear(self) -> None:
        with self._conn.cursor() as cur:
            cur.execute(f"DELETE FROM {self.table_name};")

    def close(self) -> None:
        if self._conn and not self._conn.closed:
            self._conn.close()


class PersistentPriorityQueue:
    """Thread-safe persistent priority queue keeping items ordered by priority on disk and in memory."""

    def __init__(
        self,
        storage: Optional[BaseStorageBackend] = None,
        db_path: Optional[str] = "priority_queue.db",
        storage_type: str = "sqlite",
        pg_connection_string: Optional[str] = None,
    ):
        self._lock = threading.RLock()
        self._items: Dict[Union[str, int], QueueItem] = {}

        self._min_heap: List[Union[str, int]] = []
        self._max_heap: List[Union[str, int]] = []
        self._min_pos: Dict[Union[str, int], int] = {}
        self._max_pos: Dict[Union[str, int], int] = {}

        if storage is not None:
            self.storage = storage
        elif storage_type.lower() == "postgresql":
            if not pg_connection_string:
                raise ValueError("pg_connection_string is required for PostgreSQL storage backend.")
            self.storage = PostgreSQLStorage(connection_string=pg_connection_string)
        elif storage_type.lower() == "json":
            self.storage = JSONFileStorage(filepath=db_path or "priority_queue.json")
        else:
            self.storage = SQLiteFileStorage(db_filepath=db_path or "priority_queue.db")

        self._recover_state()

    def _recover_state(self) -> None:
        """Loads all saved items from disk and rebuilds priority lists in memory."""
        with self._lock:
            self._items.clear()
            self._min_heap.clear()
            self._max_heap.clear()
            self._min_pos.clear()
            self._max_pos.clear()

            persisted_items = self.storage.load_all()
            for item in persisted_items:
                self._items[item.item_id] = item

                min_idx = len(self._min_heap)
                self._min_heap.append(item.item_id)
                self._min_pos[item.item_id] = min_idx
                self._move_up_min(min_idx)

                max_idx = len(self._max_heap)
                self._max_heap.append(item.item_id)
                self._max_pos[item.item_id] = max_idx
                self._move_up_max(max_idx)

    def _compare_min(self, id1: Union[str, int], id2: Union[str, int]) -> bool:
        item1 = self._items[id1]
        item2 = self._items[id2]
        if item1.priority != item2.priority:
            return item1.priority < item2.priority
        return item1.created_at < item2.created_at

    def _compare_max(self, id1: Union[str, int], id2: Union[str, int]) -> bool:
        item1 = self._items[id1]
        item2 = self._items[id2]
        if item1.priority != item2.priority:
            return item1.priority > item2.priority
        return item1.created_at < item2.created_at

    def _swap_min(self, i: int, j: int) -> None:
        id_i, id_j = self._min_heap[i], self._min_heap[j]
        self._min_heap[i], self._min_heap[j] = id_j, id_i
        self._min_pos[id_i] = j
        self._min_pos[id_j] = i

    def _swap_max(self, i: int, j: int) -> None:
        id_i, id_j = self._max_heap[i], self._max_heap[j]
        self._max_heap[i], self._max_heap[j] = id_j, id_i
        self._max_pos[id_i] = j
        self._max_pos[id_j] = i

    def _move_up_min(self, idx: int) -> None:
        while idx > 0:
            parent = (idx - 1) // 2
            if self._compare_min(self._min_heap[idx], self._min_heap[parent]):
                self._swap_min(idx, parent)
                idx = parent
            else:
                break

    def _move_down_min(self, idx: int) -> None:
        n = len(self._min_heap)
        while 2 * idx + 1 < n:
            left = 2 * idx + 1
            right = left + 1
            smallest = idx

            if left < n and self._compare_min(self._min_heap[left], self._min_heap[smallest]):
                smallest = left
            if right < n and self._compare_min(self._min_heap[right], self._min_heap[smallest]):
                smallest = right

            if smallest != idx:
                self._swap_min(idx, smallest)
                idx = smallest
            else:
                break

    def _move_up_max(self, idx: int) -> None:
        while idx > 0:
            parent = (idx - 1) // 2
            if self._compare_max(self._max_heap[idx], self._max_heap[parent]):
                self._swap_max(idx, parent)
                idx = parent
            else:
                break

    def _move_down_max(self, idx: int) -> None:
        n = len(self._max_heap)
        while 2 * idx + 1 < n:
            left = 2 * idx + 1
            right = left + 1
            largest = idx

            if left < n and self._compare_max(self._max_heap[left], self._max_heap[largest]):
                largest = left
            if right < n and self._compare_max(self._max_heap[right], self._max_heap[largest]):
                largest = right

            if largest != idx:
                self._swap_max(idx, largest)
                idx = largest
            else:
                break

    def insert(
        self,
        item_id: Union[str, int],
        priority: Union[float, int],
        data: Any = None,
    ) -> None:
        """Inserts a new item or updates an existing item's priority and data."""
        with self._lock:
            priority_val = float(priority)
            if item_id in self._items:
                self.update(item_id, priority=priority_val, data=data)
                return

            item = QueueItem(item_id=item_id, priority=priority_val, data=data)
            self.storage.save_item(item)

            self._items[item_id] = item

            min_idx = len(self._min_heap)
            self._min_heap.append(item_id)
            self._min_pos[item_id] = min_idx
            self._move_up_min(min_idx)

            max_idx = len(self._max_heap)
            self._max_heap.append(item_id)
            self._max_pos[item_id] = max_idx
            self._move_up_max(max_idx)

    def extract_min(self) -> Optional[Tuple[Union[str, int], float, Any]]:
        """Removes and returns the item with the minimum priority value (highest urgency)."""
        with self._lock:
            if not self._min_heap:
                return None
            min_id = self._min_heap[0]
            item = self._items[min_id]
            self.delete(min_id)
            return (item.item_id, item.priority, item.data)

    def extract_max(self) -> Optional[Tuple[Union[str, int], float, Any]]:
        """Removes and returns the item with the maximum priority value (lowest urgency)."""
        with self._lock:
            if not self._max_heap:
                return None
            max_id = self._max_heap[0]
            item = self._items[max_id]
            self.delete(max_id)
            return (item.item_id, item.priority, item.data)

    def peek(
        self, mode: str = "min"
    ) -> Optional[Tuple[Union[str, int], float, Any]]:
        """Returns the top minimum or maximum item without removing it."""
        with self._lock:
            if not self._items:
                return None
            if mode.lower() == "max":
                max_id = self._max_heap[0]
                item = self._items[max_id]
            else:
                min_id = self._min_heap[0]
                item = self._items[min_id]
            return (item.item_id, item.priority, item.data)

    def peek_min(self) -> Optional[Tuple[Union[str, int], float, Any]]:
        return self.peek(mode="min")

    def peek_max(self) -> Optional[Tuple[Union[str, int], float, Any]]:
        return self.peek(mode="max")

    def update(
        self,
        item_id: Union[str, int],
        priority: Optional[Union[float, int]] = None,
        data: Any = None,
    ) -> bool:
        """Updates priority or data of an existing item."""
        with self._lock:
            if item_id not in self._items:
                return False

            item = self._items[item_id]
            old_priority = item.priority

            if priority is not None:
                item.priority = float(priority)
            if data is not None:
                item.data = data

            self.storage.update_item(item)

            if priority is not None and item.priority != old_priority:
                min_idx = self._min_pos[item_id]
                self._move_up_min(min_idx)
                self._move_down_min(min_idx)

                max_idx = self._max_pos[item_id]
                self._move_up_max(max_idx)
                self._move_down_max(max_idx)

            return True

    def delete(self, item_id: Union[str, int]) -> bool:
        """Deletes an item from the queue by its ID."""
        with self._lock:
            if item_id not in self._items:
                return False

            self.storage.delete_item(item_id)

            min_idx = self._min_pos[item_id]
            last_min_id = self._min_heap.pop()
            del self._min_pos[item_id]

            if min_idx < len(self._min_heap):
                self._min_heap[min_idx] = last_min_id
                self._min_pos[last_min_id] = min_idx
                self._move_up_min(min_idx)
                self._move_down_min(min_idx)

            max_idx = self._max_pos[item_id]
            last_max_id = self._max_heap.pop()
            del self._max_pos[item_id]

            if max_idx < len(self._max_heap):
                self._max_heap[max_idx] = last_max_id
                self._max_pos[last_max_id] = max_idx
                self._move_up_max(max_idx)
                self._move_down_max(max_idx)

            del self._items[item_id]
            return True

    def is_empty(self) -> bool:
        """Returns True if the queue has no items."""
        with self._lock:
            return len(self._items) == 0

    def get(self, item_id: Union[str, int]) -> Optional[Tuple[Union[str, int], float, Any]]:
        """Retrieves item by ID without changing queue state."""
        with self._lock:
            item = self._items.get(item_id)
            if item is None:
                return None
            return (item.item_id, item.priority, item.data)

    def clear(self) -> None:
        """Clears all items from the queue and storage."""
        with self._lock:
            self.storage.clear()
            self._items.clear()
            self._min_heap.clear()
            self._max_heap.clear()
            self._min_pos.clear()
            self._max_pos.clear()

    def close(self) -> None:
        """Closes the storage connection."""
        with self._lock:
            self.storage.close()

    def __len__(self) -> int:
        with self._lock:
            return len(self._items)

    def __contains__(self, item_id: Union[str, int]) -> bool:
        with self._lock:
            return item_id in self._items

    def __repr__(self) -> str:
        with self._lock:
            return f"<PersistentPriorityQueue items={len(self._items)} storage={type(self.storage).__name__}>"
