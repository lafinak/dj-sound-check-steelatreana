#!/usr/bin/env python3
"""Spúšťač: hlavný skript je v .claude/skills/skontroluj-playlist/scripts/skontroluj.py"""
import os
import runpy
import sys

SKRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                      ".claude", "skills", "skontroluj-playlist", "scripts", "skontroluj.py")
sys.argv[0] = SKRIPT
runpy.run_path(SKRIPT, run_name="__main__")
