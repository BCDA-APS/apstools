"""
Test the callback(s) for writing SPEC data files.
"""

import gzip
import json
import pathlib
from contextlib import nullcontext as does_not_raise

import pytest
import spec2nexus.spec
from bluesky import RunEngine
from bluesky import plans as bp
from ophyd import SoftPositioner

from ...conftest import _load_catalog
from ...utils import replay
from ..callback_base import FileWriterCallbackBase
from ..spec_file_writer import SpecWriterCallback
from ..spec_file_writer import SpecWriterCallback2

ISSUE_1083_DATA = """
#F spec.dat
#E 1746668725.1978145
#D Wed May 07 20:45:25 2025
#C Bluesky  user = prjemian  host = zap
#O0
#o0
#C Wed May 07 20:45:26 2025.  num_events_primary = 0
#C Wed May 07 20:45:26 2025.  exit_status = fail
"""

PATH: pathlib.Path = pathlib.Path(__file__).parent
TEST_DATA = pathlib.Path(__file__).parent.parent.parent / "tests"


def catalog_test_runs():
    """Generator for all runs in all test catalogs (loaded from .json.gz)."""
    for cat_name in ("apstools", "usaxs"):
        cat = _load_catalog(TEST_DATA / f"{cat_name}.json.gz")
        for uid in cat:
            assert isinstance(uid, str)
            yield cat[uid]


@pytest.mark.parametrize("callback", [SpecWriterCallback, SpecWriterCallback2])
def test_filename_defined(callback: FileWriterCallbackBase):
    """Test that default file name is not 'None'."""
    specwriter: FileWriterCallbackBase = callback()
    assert specwriter is not None
    assert specwriter.spec_filename is not None


def test_issue_1059(tempdir: pytest.fixture):
    """
    AttributeError: 'SpecWriterCallback2' object has no attribute 'data_labels'
    """
    data_file: pathlib.Path = tempdir / "issue_1059.dat"
    sig: SoftPositioner = SoftPositioner(name="sig", init_pos=0)

    documents: list = []

    def doc_collector(*args) -> None:
        nonlocal documents

        documents.append(args)

    with does_not_raise():
        specwriter: FileWriterCallbackBase = SpecWriterCallback2()
        specwriter.newfile(data_file)
        assert hasattr(specwriter, "data_labels")

        RE: RunEngine = RunEngine()
        RE.subscribe(specwriter.receiver)

        assert len(documents) == 0
        num_counts: int = 5
        RE(bp.count([sig], num=num_counts), doc_collector)
        assert len(documents) == 3 + num_counts  # start, descriptor, n events, stop


def test_issue_1083(tempdir: pytest.fixture):
    """
    ValueError raised on open data file to append & the file contains no runs.

    ``ValueError: max() arg is an empty sequence``
    """
    data_file = tempdir / "issue_1083.dat"

    with open(data_file, "w") as f:
        f.write(f"{ISSUE_1083_DATA.strip()}\n")
    assert data_file.exists()

    specwriter: FileWriterCallbackBase = SpecWriterCallback2()
    assert specwriter.newfile(data_file) == data_file


def test_issue_1134_append_to_header_only_spec_file(tempdir: pytest.fixture):
    data_file = tempdir / "issue_1134.dat"
    sig = SoftPositioner(name="sig", init_pos=0)

    with open(data_file, "w") as f:
        f.write(f"{ISSUE_1083_DATA.strip()}\n")
    assert data_file.exists()

    specwriter: FileWriterCallbackBase = SpecWriterCallback2()
    RE = RunEngine({})

    with does_not_raise():
        specwriter.newfile(data_file, RE=RE)
        RE.subscribe(specwriter.receiver)
        RE(bp.count([sig], num=1))

    sdf = spec2nexus.spec.SpecDataFile(str(data_file))
    assert len(sdf.scans) == 1
    assert sdf.getScanNumbers() == ["1"]


@pytest.mark.parametrize("run", list(catalog_test_runs()))
def test_issue_1084_from_catalog(
    run,
    tempdir: pytest.fixture,
):
    """
    Process run using SpecWriterCallback2.
    """
    with does_not_raise():
        data_file: pathlib.Path = tempdir / "issue_1084.dat"

        specwriter: FileWriterCallbackBase = SpecWriterCallback2()
        specwriter.newfile(data_file)
        replay(run, specwriter.receiver)


@pytest.mark.parametrize(
    "json_run",
    [f for f in PATH.iterdir() if str(f).endswith(".json")],
)
def test_issue_1084_from_json(json_run: pathlib.Path, tempdir: pytest.fixture):
    """
    Process JSON file with run documents using SpecWriterCallback2.
    """
    with does_not_raise():
        data_file: pathlib.Path = tempdir / "issue_1084.dat"
        assert json_run.exists()

        specwriter: FileWriterCallbackBase = SpecWriterCallback2()
        docs = json.loads(open(json_run).read())
        specwriter.newfile(data_file)
        for key, doc in docs:
            specwriter.receiver(key, doc)


# -----------------------------------------------------------------------------
# :author:    BCDA
# :copyright: (c) 2017-2026, UChicago Argonne, LLC
#
# Distributed under the terms of the Argonne National Laboratory Open Source License.
#
# The full license is in the file LICENSE.txt, distributed with this software.
# -----------------------------------------------------------------------------
