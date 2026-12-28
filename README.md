# Trade Journal

Install installers/JournalSetup.exe on Windows for the current user. Launch Trade Journal once. It opens in its own Edge or Chrome window. Keep the window open while using Android. The local address requires a fresh session on each launch.

Open one 64-bit MetaTrader 5 terminal and sign in there. The journal checks for the running terminal every ten seconds. No trading permission, journal password or broker credentials are needed. This journal never sends orders. The desktop terminal must have the account history available. The account menu separates manual entries and server/login/currency combinations. The default view follows the terminal until an account is selected explicitly.

The installer uses a new trading_journal.db alongside the executable under %LOCALAPPDATA%\Trade Journal. To keep an existing journal, before first launch copy the existing database there with both applications stopped. Never overwrite an existing database without backing it up. Running python app.py from source uses this project's database instead. Install requirements.txt in the Windows Python environment first. 

## Android companion

Install installers/Journal.apk on Android 8 or newer. Windows needs Android SDK Platform-Tools on PATH or under %LOCALAPPDATA%/Android/Sdk/platform-tools.

On Android 11 or newer, connect the phone and PC to the same trusted Wi-Fi network. Enable Wireless debugging under Developer options. In the PC journal, open Manage → Android connection. Enter the phone IP and connection port shown on the main Wireless debugging screen. Tap Pair device with pairing code on Android. Enter the separate pairing port and the six-digit code in the PC journal and click Connect Wi-Fi. Leave the code blank for a paired phone when reconnecting. The connection port may change. Reconnect after restarting the journal. USB debugging with a data cable is also supported.

Debugging grants the paired computer broad device access. Use only a trusted PC. Disable debugging after use. The APK uses a development signature.

Android displays the PC journal, including trades placed on mobile for the same broker account after they reach the desktop terminal. The phone has no independent MT5 login or background collector. CSV export is desktop only.

## Accounting

One record per fully closed MT5 position identifier. Partial exits remain outside closed analytics until flat. Reversals are grouped as Mixed with execution price and size omitted. P&L includes profit, commission, fee and swap on associated buy/sell deals. Separate balance adjustments, deposits and unattributed charges are excluded. Open P&L includes swap. Broker corrections update matching records, but previously saved records missing from a later history query are retained. Full available history is scanned each poll. Legacy manual P&L is preserved. Review older entries against statements. Use one currency in the manual journal.

## Analytics

All time is the default. Sync requests the full deal range exposed by MT5. The earliest displayed fill is the earliest known execution. Compare it against the broker statement if older records are archived. The account archive includes partial fills and balance events. Only flat positions appear in the closed trade graphs.

AI analytics fits regularized logistic regression locally after 150 eligible completed positions. The model excludes mixed reversals and manual entries. It uses symbol, direction, weekday and four-hour UTC entry block. The latest 20% by entry time are held out. Earlier trades still open at the cutoff do not enter training. Test accuracy, majority baseline and Brier score describe this sample only.

## Build and test

Run python -m unittest test_journal and python smoke.py (requires Edge with port 5786 free). Build Android with android.ps1 using Android Studio JBR and SDK 36. Build Windows with python -m PyInstaller TradeJournal.spec and compile Journal.iss in Inno Setup. Use a disposable JOURNAL_DB path for TradeJournal.exe --check.

## Render

Use the Python web service in render.yaml. Existing services should install requirements.txt, run gunicorn app:app and use /health. The Render environment serves a read-only example with simulated trades and model evaluation. Hosted mode does not open the desktop database, pair phones or connect to MT5. Set JOURNAL_PREVIEW=1 to test this mode locally.
