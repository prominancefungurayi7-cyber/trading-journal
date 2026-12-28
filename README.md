# Trade Journal

Install dist/JournalSetup.exe on Windows for the current user. Launch Trade Journal once and leave its console running. Close the console to stop it. Allow the browser to open automatically. The local address requires a fresh session on each launch.

Open one 64-bit MetaTrader 5 terminal and sign in there. The journal checks for the running terminal every ten seconds. No trading permission, journal password or broker credentials are needed. This journal never sends orders. The desktop terminal must have the account history available. The account menu separates manual entries and server/login/currency combinations. The default view follows the terminal until an account is selected explicitly.

The installer uses a new trading_journal.db alongside the executable under %LOCALAPPDATA%\Trade Journal. To keep an existing journal, before first launch copy the existing database there with both applications stopped. Never overwrite an existing database without backing it up. Running python app.py from source uses this project's database instead. Install requirements.txt in the Windows Python environment first. The old Procfile is unsuitable for this local desktop application.

## Android companion

Install Journal.apk on Android 8 or newer. On Windows install Android SDK Platform-Tools with adb on PATH or under %LOCALAPPDATA%\Android\Sdk\platform-tools. Enable developer options and USB debugging on the phone. Use a data cable, select only a trusted PC, and authorize its debugging prompt. Connect one phone. Click Pair Android in the PC dashboard. This creates an adb reverse connection and opens the companion automatically. Keep USB attached and pair again after reconnecting or restarting the PC journal. Disable debugging when finished. The APK uses a development signature.

Android displays the PC journal, including trades placed on mobile for the same broker account after they reach the desktop terminal. The phone has no independent MT5 login or background collector. CSV export is desktop only.

## Accounting

One record per fully closed MT5 position identifier. Partial exits remain outside closed analytics until flat. Reversals are grouped as Mixed with execution price and size omitted. P&L includes profit, commission, fee and swap on associated buy/sell deals. Separate balance adjustments, deposits and unattributed charges are excluded. Open P&L includes swap. Broker corrections update matching records, but previously saved records missing from a later history query are retained. Full available history is scanned each poll. Legacy manual P&L is preserved. Review older entries against statements. Use one currency in the manual journal.

## Build and test

Run python -m unittest test_journal and python smoke.py (requires Edge with port 5786 free). Build Android with android.ps1 using Android Studio JBR and SDK 36. Build Windows with python -m PyInstaller TradeJournal.spec and compile Journal.iss in Inno Setup. Use a disposable JOURNAL_DB path for TradeJournal.exe --check.
