import pathlib
import tempfile

import pytest


@pytest.fixture()
def tempdir() -> pathlib.Path:
    """Temporary directory for testing."""
    tempdir: str = tempfile.mkdtemp()
    path: pathlib.Path = pathlib.Path(tempdir)
    yield path

    # empty tempdir, then delete it
    for f in path.iterdir():
        if f.is_file():
            f.unlink()
    path.rmdir()


# -----------------------------------------------------------------------------
# :author:    BCDA
# :copyright: (c) 2017-2026, UChicago Argonne, LLC
#
# Distributed under the terms of the Argonne National Laboratory Open Source License.
#
# The full license is in the file LICENSE.txt, distributed with this software.
# -----------------------------------------------------------------------------
