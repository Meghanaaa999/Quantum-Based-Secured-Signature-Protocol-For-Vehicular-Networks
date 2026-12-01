@echo off
:: Build and run the VANET project inside the OMNeT++ MSYS2 shell.
:: Usage: run_project.cmd [ConfigName]   (default: Small)
::
:: Delegates to the verified space-free entry point: this file lives in
:: a path with spaces ("Default Project"), which the MSYS2 wrapper
:: cannot pass through reliably.
set CONFIG=%1
if "%CONFIG%"=="" set CONFIG=Small
call "C:\Users\tonda\omnetpp-6.0.3\run_project.cmd" %CONFIG%
