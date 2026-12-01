@echo off
:: Export VANET scalar results to CSV (for Excel / VS Code).
:: Usage: export_csv.cmd
::
:: Delegates to the verified space-free entry point: this file lives in
:: a path with spaces ("Default Project"), which the MSYS2 wrapper
:: cannot pass through reliably.
call "C:\Users\tonda\omnetpp-6.0.3\export_csv.cmd"
