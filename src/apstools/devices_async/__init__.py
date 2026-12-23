"""Awaitable devices and support based on the optional ophyd-async library."""

from .aps_machine import ApsMachine
from .area_detector_factory import ad_creator_async
from .area_detector_providers import ADFilenameProvider
from .area_detector_providers import ADPathProvider
from .area_detector_writers import hdf
from .area_detector_writers import jpeg
from .area_detector_writers import tiff
from .perkin_elmer import PerkinElmerDetector
from .perkin_elmer import PerkinElmerDriverIO
from .perkin_elmer import PerkinElmerSyncMode
from .perkin_elmer import PerkinElmerTriggerLogic
from .perkin_elmer import PerkinElmerTriggerMode

# -----------------------------------------------------------------------------
# :author:    BCDA
# :copyright: (c) 2017-2026, UChicago Argonne, LLC
#
# Distributed under the terms of the Argonne National Laboratory Open Source License.
#
# The full license is in the file LICENSE.txt, distributed with this software.
# -----------------------------------------------------------------------------
