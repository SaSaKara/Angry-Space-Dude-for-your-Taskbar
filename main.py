import sys

from pet.consts import OS_DARWIN


if __name__ == "__main__":
    if sys.platform == OS_DARWIN:
        from pet.macos import Pet

        Pet()
    else:
        from pet.app import Pet

        Pet().run()
