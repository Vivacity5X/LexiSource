"""Create local-only login credentials in the ignored .env file."""

from __future__ import annotations

import os
import re
import secrets
from pathlib import Path

from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[1]
ENV_FILE = ROOT / ".env"
USERNAME_KEY = "LEXISOURCE_USERNAME"
PASSWORD_KEY = "LEXISOURCE_PASSWORD"
SECRET_KEY = "LEXISOURCE_SESSION_SECRET"


def main() -> None:
    configured = dotenv_values(ENV_FILE) if ENV_FILE.exists() else {}
    values = {
        USERNAME_KEY: os.getenv(USERNAME_KEY) or configured.get(USERNAME_KEY) or "admin",
        PASSWORD_KEY: os.getenv(PASSWORD_KEY) or configured.get(PASSWORD_KEY),
        SECRET_KEY: os.getenv(SECRET_KEY) or configured.get(SECRET_KEY),
    }
    generated_password = values[PASSWORD_KEY] is None
    generated_secret = values[SECRET_KEY] is None
    if generated_password:
        values[PASSWORD_KEY] = secrets.token_urlsafe(24)
    if generated_secret:
        values[SECRET_KEY] = secrets.token_urlsafe(48)
    if not re.fullmatch(r"[A-Za-z0-9_.@-]{1,80}", str(values[USERNAME_KEY])):
        raise SystemExit("LEXISOURCE_USERNAME must use only letters, numbers, dot, underscore, @, or hyphen.")
    if len(str(values[PASSWORD_KEY])) < 12:
        raise SystemExit("LEXISOURCE_PASSWORD must be at least 12 characters. Set it in .env and rerun.")
    if len(str(values[SECRET_KEY])) < 32:
        raise SystemExit("LEXISOURCE_SESSION_SECRET must be at least 32 characters. Set it in .env and rerun.")

    missing = [key for key in (USERNAME_KEY, PASSWORD_KEY, SECRET_KEY) if not (os.getenv(key) or configured.get(key))]
    if missing:
        with ENV_FILE.open("a", encoding="utf-8", newline="\n") as env_file:
            if ENV_FILE.exists() and ENV_FILE.stat().st_size:
                env_file.write("\n")
            for key in missing:
                env_file.write(f"{key}={values[key]}\n")

    print("Local LexiSource login is configured.")
    print(f"Username: {values[USERNAME_KEY]}")
    if generated_password:
        print(f"Generated password (save it now): {values[PASSWORD_KEY]}")
    else:
        print("Password kept private; it is already configured in the environment or .env file.")
    print("Credentials are stored in the Git-ignored .env file for this local installation.")


if __name__ == "__main__":
    main()
