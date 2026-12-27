#!/bin/sh
# removes the Karen keyboards and undoes the settings made by install.sh
exec sh "$(cd "$(dirname "$0")" && pwd)/install.sh" --remove
