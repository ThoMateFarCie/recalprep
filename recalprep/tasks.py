"""Taches longues executees en arriere-plan, avec progression consultable par l'interface."""
import threading
import time
import traceback
import uuid
from typing import Callable, Dict, Optional

_tasks: Dict[str, "Task"] = {}
_lock = threading.Lock()


class Task:
    def __init__(self, title: str):
        self.id = uuid.uuid4().hex[:10]
        self.title = title
        self.progress = 0.0      # 0..1
        self.status = ""
        self.log = []
        self.done = False
        self.error: Optional[str] = None
        self.result = None
        self.started = time.time()
        self.cancelled = False

    def say(self, msg: str):
        self.status = msg
        self.log.append(msg)
        if len(self.log) > 500:
            self.log = self.log[-500:]

    def to_dict(self) -> dict:
        return dict(id=self.id, title=self.title, progress=round(self.progress, 4), status=self.status,
                    log=self.log[-60:], done=self.done, error=self.error, result=self.result)


def start(title: str, fn: Callable[["Task"], object]) -> Task:
    t = Task(title)
    with _lock:
        _tasks[t.id] = t

    def run():
        try:
            t.result = fn(t)
        except Exception as e:  # l'erreur est remontee a l'interface
            t.error = str(e) or e.__class__.__name__
            t.log.append(traceback.format_exc(limit=3))
        finally:
            t.progress = 1.0 if not t.error else t.progress
            t.done = True

    threading.Thread(target=run, daemon=True).start()
    return t


def get(task_id: str) -> Optional[Task]:
    return _tasks.get(task_id)
