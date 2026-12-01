@echo off
:: Build and run the VANET OMNeT++ simulation.
:: Usage: build_and_run.bat [ConfigName]   (default: General)
::
:: Delegates to the verified space-free entry point next to the
:: OMNeT++ 6.0.3 install (MSYS2 wrapper splits arguments on spaces,
:: so the runner must not live in "Default Project").
setlocal
set CONFIG=%1
if "%CONFIG%"=="" set CONFIG=General
call "C:\Users\tonda\omnetpp-6.0.3\run_project.cmd" %CONFIG%
endlocal
