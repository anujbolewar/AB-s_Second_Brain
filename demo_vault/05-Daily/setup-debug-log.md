---
title: Setup Debug Log
status: memory
tags: [setup, troubleshooting]
related: []
---

# Setup Debug Log

Everything I had to fix to get the pipeline running.

#skill:Bash:3
#skill:Docker:2
#skill:Linux:4

## Problem 1: inotifywait missing
watcher.sh failed because inotify-tools was not installed.

    sudo apt-get install -y inotify-tools

## Problem 2: Ollama not auto-starting
Created a systemd user service so `ollama serve` starts on login and restarts
on failure. Confirmed the embedding model is pulled:

    ollama pull mxbai-embed-large

## Lesson
Setup scripts with idempotent checks (command -v, pip3 show, ollama list) make
re-installation painless on a fresh machine.
