#!/bin/bash
# Foydalanish: ./robot.sh            (sinov, topshirmaydi)
#              ./robot.sh --live     (haqiqiy topshirish)
cd "$(dirname "$0")" && exec .venv/bin/python robot.py "$@"
