# Values never appear as arguments; do not upload CMakeCache.txt, object files or logs.
set(TDESKTOP_API_ID "$ENV{TELEGRAM_API_ID}" CACHE STRING "Owner's Telegram app ID" FORCE)
set(TDESKTOP_API_HASH "$ENV{TELEGRAM_API_HASH}" CACHE STRING "Owner's Telegram app hash" FORCE)
