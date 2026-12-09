"""Tests for the generic Perkin-Elmer Area Detector substitute."""

from pathlib import PurePath

from ..area_detector_providers import ADFilenameProvider
from ..area_detector_providers import ADPathProvider
from ..area_detector_writers import hdf
from ..perkin_elmer import PerkinElmerDetector
from ..perkin_elmer import PerkinElmerDriverIO
from ..perkin_elmer import PerkinElmerTriggerLogic


def test_perkin_elmer_driver_uses_documented_ioc_controls():
    """Construct Perkin-Elmer with its driver and trigger controls."""
    path_provider = ADPathProvider(
        filename_provider=ADFilenameProvider(filename="perkin_elmer"),
        directory_path=PurePath("/tmp/example_pe"),
        directory_uri="file://localhost/local/ioc/iocad/tmp/example_pe",
        create_dir_depth=-5,
    )
    det = PerkinElmerDetector(
        "pe:",
        hdf(path_provider, file_template="%s%s_%3.3d.h5"),
        name="perkin_elmer",
    )

    assert isinstance(det.driver, PerkinElmerDriverIO)
    assert isinstance(det._trigger_logic, PerkinElmerTriggerLogic)
    assert det.name == "perkin_elmer"
    assert det.driver.trigger_mode.name.endswith("trigger_mode")
