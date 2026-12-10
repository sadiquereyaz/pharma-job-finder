"""Searches now run only when the person presses "Search now". Older versions added a daily 10 AM task;
this removes it (Windows Task Scheduler or the Mac's launchd), once."""
import os
import subprocess
import sys

from jobfinder import settings as settings_mod

MARK = settings_mod.DATA / "schedule_removed"


def remove_old():
    if MARK.exists():
        return
    try:
        if sys.platform == "win32":
            subprocess.run(["schtasks", "/Delete", "/TN", "Job Finder daily search", "/F"],
                           capture_output=True, creationflags=0x08000000)
        elif sys.platform == "darwin":
            subprocess.run(["launchctl", "bootout", f"gui/{os.getuid()}/com.jobfinder.daily"], capture_output=True)
            plist = os.path.expanduser("~/Library/LaunchAgents/com.jobfinder.daily.plist")
            if os.path.exists(plist):
                os.remove(plist)
        settings_mod.DATA.mkdir(exist_ok=True)
        MARK.write_text("done")
    except Exception:
        pass
