# Persistent Priority Queue

A simple, reliable persistent priority queue in Python. It keeps items ordered by priority and automatically saves all data to disk so items are never lost if the program closes or crashes.

---

## 1. What It Does

A **Priority Queue** is a list of items where each item has a priority number. Instead of handling items in the order they arrived (first-come, first-served), the item with the highest urgency (smallest priority number) is processed first.

**Main Operations:**
- `insert(item_id, priority, data=None)`: Adds a new item, or updates an existing item.
- `extract_min()`: Takes out and returns the highest urgency item (smallest priority number).
- `extract_max()`: Takes out and returns the lowest urgency item (largest priority number).
- `peek()` / `peek_min()` / `peek_max()`: Looks at the top item without removing it.
- `update(item_id, priority=None, data=None)`: Changes the priority or data of an item.
- `delete(item_id)`: Removes an item by its ID from memory and disk.
- `is_empty()`: Checks if the queue has no items left.

---

## 2. How It Is Made

### Folder Structure

```
.
├── module.py               # Main priority queue code and storage options
├── README.md               # Project guide and explanation
├── requirements.txt        # Optional dependencies (for PostgreSQL support)
├── tests/
│   ├── test_module.py      # Core unit tests
│   └── test_persistence.py # Tests for saving and loading data safely
└── examples/
    └── demo.py             # Simple example script you can run
```

### Main Components (`module.py`)

The queue uses three main helper tools in memory:

1. **Dictionary (`self._items`)**: Stores items by ID so they can be looked up instantly in 1 step.
2. **Priority Heaps (`self._min_heap` & `self._max_heap`)**: Keeps items ordered so the highest and lowest priority items are always at the top.
3. **Index Tracker (`self._min_pos` & `self._max_pos`)**: Remembers exactly where each item is located in memory so updating or deleting an item is fast without scanning the whole list.
4. **Storage Options (`BaseStorageBackend`)**:
   - `SQLiteFileStorage` (Default): Saves data to a local database file (`.db`) using Python's built-in `sqlite3` tool (requires zero setup).
   - `JSONFileStorage`: Saves data to a standard `.json` file.
   - `PostgreSQLStorage`: Saves data to a PostgreSQL database table.

---

## 3. How It Works (Step-by-Step)

### Adding an Item (`insert`)
- Saves the item to disk first (SQLite file or JSON).
- Stores the item in the dictionary.
- Adds the item to the priority lists and moves it up to its correct spot based on priority.

### Getting the Top Priority Item (`extract_min` / `extract_max`)
- Takes the item at the top of the priority list.
- Removes it from disk and memory.
- Returns the item's `(id, priority, data)`.

### Updating an Item (`update`)
- Updates the item on disk.
- Looks up where the item is in memory instantly using the Index Tracker.
- Moves the item up or down to its new correct spot in the priority list.

### Deleting an Item (`delete`)
- Removes the item from disk storage.
- Finds the item in memory using the Index Tracker.
- Removes it and adjusts the remaining items to keep the list ordered.

### Loading Saved Items on Restart (`_recover_state`)
- When starting up after closing or crashing, it reads all saved items from disk.
- Rebuilds the priority queue in memory automatically.

---

## 4. Setup & Running Instructions

### Requirements
Python 3.8+ (uses standard built-in Python tools).

### Run the Demo
```bash
python examples/demo.py
```

### Run Tests
```bash
python -m unittest discover -s tests -p "test_*.py"
```

---

## 5. Real-World Use Cases

1. **Background Job Processing**: Run critical security fixes or payment requests before low-priority email newsletters.
2. **Network Video/Audio Streaming**: Process real-time video and voice data before large file downloads.
3. **Map Navigation (Shortest Route)**: Find the next closest turn or road point in navigation apps like Google Maps.
4. **Task Expiration & Reminders**: Automatically clear expired cache items or trigger reminders scheduled for specific times.
5. **Payment Systems**: Make sure incoming customer payments stay safe on disk even during power outages or system restarts.
