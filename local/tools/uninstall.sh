#!/bin/bash
# Removes the Desktop icon (and a daily job, if an older version added one). Your Job Finder folder (and its data) stays;
# delete it yourself if you no longer want it. Ollama stays installed (remove it from Applications if you like).
launchctl bootout "gui/$(id -u)/com.jobfinder.daily" 2>/dev/null
rm -f "$HOME/Library/LaunchAgents/com.jobfinder.daily.plist"
rm -rf "$HOME/Desktop/Job Finder.app"
pkill -f "jobfinder.server" 2>/dev/null
echo "The Job Finder Desktop icon was removed. You can now delete the Job Finder folder."
