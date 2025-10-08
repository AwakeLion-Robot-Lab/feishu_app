#!/bin/bash

set -e

TARGET_PACKAGE="attendance-handler"

pause() {
    echo "press any key to continue..."
    read -n 1 -s
}

echo "=== run ${TARGET_PACKAGE} ==="

# validate python3, uv and target package

# python3
if command -v python3 &> /dev/null; then
    echo -e "python3 has been installed, version is:  $(python --version)."
else
    echo -e "you did not install python3 yet, please check https://www.python.org/downloads/."
    pause
    exit 1
fi

# uv
if command -v uv &> /dev/null; then
    echo -e "uv has been installed, version is: $(uv --version)."
else
    echo -e "uv has not been installed, pip install now..."
    pip install uv
fi

# target package
if command -v uv pip show "${TARGET_PACKAGE}" >/dev/null 2>&1; then
    echo -e "${TARGET_PACKAGE} has been installed."
else
    echo -e "can not find make ${TARGET_PACKAGE}.whl file, sure you download  and install it."
    echo -e "the installation command like: uv pip install ${TARGET_PACKAGE}.whl, please replace the real target package .whl file name."
    pause
    exit 1
fi

# load parameters
if [ -f .env ]; then
    set -a
    source .env
    set +a
else
    echo -e "can not find .env from same dir, please check it out."
    pause
    exit 1
fi

uv run ${TARGET_PACKAGE} "$@"
exec /bin/bash