import pytest

from ...tests import IOC_AD
from ...tests import IOC_GP
from ..misc import connect_pvlist


@pytest.mark.parametrize(
    "pvlist, success",
    [
        [f"{IOC_AD}cam1:Acquire {IOC_GP}UPTIME".split(), True],
    ],
)
def test_connect_pvlist(pvlist, success):
    assert isinstance(pvlist, list)
    pvdict = connect_pvlist(pvlist)
    assert isinstance(pvdict, dict)


# -----------------------------------------------------------------------------
# :author:    BCDA
# :copyright: (c) 2017-2026, UChicago Argonne, LLC
#
# Distributed under the terms of the Argonne National Laboratory Open Source License.
#
# The full license is in the file LICENSE.txt, distributed with this software.
# -----------------------------------------------------------------------------
