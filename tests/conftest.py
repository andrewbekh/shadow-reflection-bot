import pytest

from bot.cities import Cities


@pytest.fixture(scope="session")
def cities(tmp_path_factory):
    return Cities(tmp_path_factory.mktemp("cities") / "cities.sqlite")
