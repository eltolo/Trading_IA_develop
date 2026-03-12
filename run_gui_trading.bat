@echo off
setlocal

REM Run Streamlit GUI using the python.exe from conda env 'trading' (robust even if conda isn't on PATH)

cd /d "%~dp0"

set "TRADING_PY=%USERPROFILE%\.conda\envs\trading\python.exe"
if not exist "%TRADING_PY%" (
  echo ERROR: Could not find trading env python at:
  echo   %TRADING_PY%
  echo If your conda env lives elsewhere, edit this .bat or tell me your env path.
  pause
  exit /b 1
)

"%TRADING_PY%" -c "import streamlit; print(streamlit.__version__)" 1>nul 2>nul
if errorlevel 1 (
  echo ERROR: streamlit is not installed in conda env 'trading'.
  echo Run this in a terminal:
  echo   conda activate trading
  echo   python -m pip install streamlit
  pause
  exit /b 1
)

"%TRADING_PY%" -m streamlit run .\scripts\gui_streamlit.py

endlocal
