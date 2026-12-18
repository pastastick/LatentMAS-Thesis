import traceback
from multiprocessing import Manager, Process
from typing import Optional, Tuple

def _worker(ns, code: str) -> None:
    try:
        exec(code, {})
        ns["ok"], ns["error"] = True, None
    except BaseException:
        ns["ok"], ns["error"] = False, traceback.format_exc()

def run_with_timeout(code: str, timeout: int = 10) -> Tuple[bool, Optional[str]]:
    with Manager() as manager:
        ns = manager.dict()
        p = Process(target=_worker, args=(ns, code))
        p.start()
        p.join(timeout)
        if p.is_alive():
            p.terminate()
            p.join()
            return False, f"TimeoutError: eksekusi melewati {timeout} detik"
        return bool(ns.get("ok", False)), ns.get("error")
