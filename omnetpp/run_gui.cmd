@echo off
:: Build and open the Qtenv GUI animation of the VANET simulation.
:: Usage: run_gui.cmd [ConfigName]   (default: Small)
::
:: Delegates to the verified space-free entry point: this file lives in
:: a path with spaces ("Default Project"), which the MSYS2 wrapper
:: cannot pass through reliably.
set CONFIG=%1
if "%CONFIG%"=="" set CONFIG=Small
call "C:\Users\tonda\omnetpp-6.0.3\run_gui.cmd" %CONFIG%
