@echo off
setlocal
cd /d "%~dp0"
title Recalprep

set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY (
  python -c "import sys; sys.exit(0 if sys.version_info>=(3,8) else 1)" >nul 2>nul && set "PY=python"
)
if not defined PY (
  echo.
  echo Python 3 n'est pas installe sur cet ordinateur.
  echo Installe-le depuis https://www.python.org/downloads/ en cochant "Add python.exe to PATH",
  echo puis relance ce fichier.
  echo.
  start "" "https://www.python.org/downloads/"
  pause
  exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
  echo Premiere utilisation : preparation de l'outil, patiente une minute...
  %PY% -m venv .venv
)
set "VPY=.venv\Scripts\python.exe"
if not exist %VPY% set "VPY=%PY%"

fc /b requirements.txt .venv\requirements.ok >nul 2>nul
if errorlevel 1 (
  %VPY% -m pip install --disable-pip-version-check -q -r requirements.txt && copy /y requirements.txt .venv\requirements.ok >nul
)

%VPY% -m recalprep %*
if errorlevel 1 pause
