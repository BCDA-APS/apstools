from pathlib import Path

from .. import __version__


def test_Version():
    assert isinstance(__version__, str)
    assert len(__version__) >= len("#.#.#")


def test_package_data():
    test_data = Path(__file__).parent
    assert (test_data / "apstools.json.gz").is_file()
    assert (test_data / "usaxs.json.gz").is_file()


def test_source_package_data():
    devices = Path(__file__).parents[1] / "devices"
    migration = Path(__file__).parents[1] / "migration"
    assert (devices / "aps_cycle_info.yml").is_file()
    assert (devices / "pss_shutter.db").is_file()
    assert (devices / "pss_shutter.ui").is_file()
    assert (migration / "config").is_file()


# -----------------------------------------------------------------------------
# :author:    BCDA
# :copyright: (c) 2017-2026, UChicago Argonne, LLC
#
# Distributed under the terms of the Argonne National Laboratory Open Source License.
#
# The full license is in the file LICENSE.txt, distributed with this software.
# -----------------------------------------------------------------------------
