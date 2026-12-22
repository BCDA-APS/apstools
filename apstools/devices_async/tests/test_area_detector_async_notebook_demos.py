"""Tests from the awaitable notebook demos."""

from contextlib import nullcontext as does_not_raise
from pathlib import Path
from urllib.parse import urlparse
from uuid import uuid4

import pytest
from bluesky import RunEngine
from bluesky import plan_stubs as bps
from bluesky import plans as bp
from bluesky.utils import plan
from bluesky_tiled_plugins import TiledWriter
from ophyd_async.core import UUIDFilenameProvider
from ophyd_async.core import TriggerInfo
from ophyd_async.epics.adcore._data_logic import ADFileWriteMode
from tiled.client import from_uri
from tiled.server import SimpleTiledServer

from ...tests import BLUESKY_MOUNT_PATH
from ...tests import IOC_AD
from ..area_detector_factory import ad_creator_async

IOC_ROOT_PATH = Path("/tmp")
CLIENT_URI = f"file://localhost/{BLUESKY_MOUNT_PATH.as_posix().lstrip('/')}"

AD_DEFAULT_SETTINGS = [
    {
        "hdf.create_directory": 0,
        "hdf.enable_callbacks": "Disable",
    },
    {
        "driver.image_mode": "Continuous",
        "driver.num_images": 100,
        "driver.acquire_time": 0.001,
        "driver.acquire_period": 0.005,
        "hdf.file_path": "",
        "hdf.file_name": "",
        "hdf.file_template": "",
        "hdf.file_number": 0,
        "hdf.auto_increment": False,
        "hdf.file_write_mode": "Single",
        "hdf.num_capture": 1,
        "hdf.compression": "None",
        "hdf.auto_save": False,
        "hdf.blocking_callbacks": False,
        "hdf.lazy_open": False,
        "hdf.swmr_mode": False,
        "hdf.num_frames_chunks": 0,
        "hdf.chunk_size_auto": True,
        "hdf.num_extra_dims": 0,
    },
]


def matching_files(path, glob_pattern):
    """Return a list of files matching the glob pattern."""
    return set(path.rglob(glob_pattern))


@plan
def ad_setup(detector, timeout=15, skip_unknown=False, **config):
    """General purpose plan stub to set detector values.

    Does not provide sequencing between settings. Any
    ordering-dependent configuration must be split into
    multiple calls or handled by another plan.
    """
    settings = []
    for key, value in config.items():
        signal = None

        parts = key.split(".")
        if len(parts) == 2:
            plugin = getattr(detector, parts[0], None)
            if plugin is None and skip_unknown:
                continue
            signal = getattr(plugin, parts[1], None)
            if signal is None and skip_unknown:
                continue
        elif len(parts) == 1:
            signal = getattr(detector, key, None)

        if signal is None:
            if len(parts) < 1 or len(parts) > 2:
                raise KeyError(f"Unsupported {key=!r} in {detector=}")
            else:
                raise KeyError(f"Unrecognized {key=!r} in {detector=}")

        settings.append(signal)
        settings.append(value)

    if len(settings):
        yield from bps.mv(*settings, timeout=timeout)


@pytest.mark.iocs
@pytest.mark.parametrize(
    "config, context",
    [
        pytest.param(
            {
                "num_count": 1,
                "specifications": {
                    "plugin_list": ["image"],
                },
                "settings": [{}],
            },
            pytest.raises(KeyError, match="no HDF data key"),
            id="image-only---no-files",
        ),
        pytest.param(
            {
                "num_count": 1,
                "specifications": {
                    "plugin_list": ["image"],
                    "directory_path": IOC_ROOT_PATH,
                    "directory_uri": (CLIENT_URI),
                    "filename_provider": UUIDFilenameProvider(),
                    "create_dir_depth": -3,
                },
                "settings": [
                    {
                        "hdf.compression": "LZ4",
                    },
                ],
                "expected": {
                    "shape": [1, 1024, 1024],
                    "#files": 1,
                },
            },
            does_not_raise(),
            id="de_0_adsim_hdf5_basic---1-frame",
        ),
        pytest.param(
            {
                "num_count": 5,
                "specifications": {
                    "plugin_list": ["image"],
                    "directory_path": IOC_ROOT_PATH,
                    "directory_uri": (CLIENT_URI),
                    "filename_provider": UUIDFilenameProvider(),
                    "create_dir_depth": -3,
                },
                "settings": [
                    {
                        "hdf.compression": "LZ4",
                    },
                ],
                "expected": {
                    "shape": [5, 1024, 1024],
                    "#files": 1,
                },
            },
            does_not_raise(),
            id="de_0_adsim_hdf5_basic---5-frames",
        ),
        pytest.param(
            {
                "num_count": 1,
                "specifications": {
                    "plugin_list": ["image", "pva", "roi1", "stats1"],
                    "writer_specs": {
                        "hdf": {
                            "args": [
                                {
                                    "type": "apstools.devices_async.ADPathProvider",
                                    "kwargs": {
                                        "filename_provider": {
                                            "type": "apstools.devices_async.ADFilenameProvider",
                                            "kwargs": {"filename": "adsimoa"},
                                        },
                                        "directory_path": IOC_ROOT_PATH,
                                        "directory_uri": (CLIENT_URI),
                                        "create_dir_depth": -5,
                                    },
                                }
                            ],
                            "kwargs": {"file_template": "%s%s_%3.3d.h5"},
                        }
                    },
                },
                "settings": [
                    {
                        "hdf.compression": "LZ4",
                        "hdf.file_path": str(IOC_ROOT_PATH),
                        "hdf.file_name": f"adsim_test_{uuid4().hex}",
                        "hdf.file_template": "%s%s_%3.3d.h5",
                    },
                ],
                "expected": {
                    "shape": [1, 1024, 1024],
                    "#files": 1,
                },
            },
            does_not_raise(),
            id="de_1_adsim_hdf5_custom_names---1-frame",
        ),
        pytest.param(
            {
                "num_count": 5,
                "specifications": {
                    "plugin_list": ["image", "pva", "roi1", "stats1"],
                    "writer_specs": {
                        "hdf": {
                            "args": [
                                {
                                    "type": "apstools.devices_async.ADPathProvider",
                                    "kwargs": {
                                        "filename_provider": {
                                            "type": "apstools.devices_async.ADFilenameProvider",
                                            "kwargs": {"filename": "adsimoa"},
                                        },
                                        "directory_path": IOC_ROOT_PATH,
                                        "directory_uri": (CLIENT_URI),
                                        "create_dir_depth": -5,
                                    },
                                }
                            ],
                            "kwargs": {"file_template": "%s%s_%3.3d.h5"},
                        }
                    },
                },
                "settings": [
                    {
                        "hdf.compression": "LZ4",
                        "hdf.file_path": str(IOC_ROOT_PATH),
                        "hdf.file_name": f"adsim_test_{uuid4().hex}",
                        "hdf.file_template": "%s%s_%3.3d.h5",
                    },
                ],
                "expected": {
                    "shape": [5, 1024, 1024],
                    "#files": 1,
                },
            },
            does_not_raise(),
            id="de_1_adsim_hdf5_custom_names---5-frames",
        ),
        pytest.param(
            {
                "num_count": 1,
                "specifications": {
                    "plugin_list": ["image"],
                    "writer_specs": {
                        "hdf": {
                            "args": [
                                {
                                    "type": "apstools.devices_async.ADPathProvider",
                                    "kwargs": {
                                        "filename_provider": {
                                            "type": "apstools.devices_async.ADFilenameProvider",
                                            "kwargs": {"filename": "adsimoa"},
                                        },
                                        "directory_path": IOC_ROOT_PATH,
                                        "directory_uri": (CLIENT_URI),
                                        "create_dir_depth": -5,
                                    },
                                }
                            ],
                            "kwargs": {
                                "file_template": "%s%s_%3.3d.h5",
                                "single_file": True,
                            },
                        }
                    },
                },
                "settings": [
                    {
                        "driver.image_mode": "Single",
                        "driver.num_images": 1,
                        "hdf.compression": "LZ4",
                        "hdf.file_path": str(IOC_ROOT_PATH),
                        "hdf.file_name": f"adsim_test_{uuid4().hex}",
                        "hdf.file_template": "%s%s_%3.3d.h5",
                    },
                ],
                "expected": {
                    "shape": [1, 1, 1024, 1024],
                    "#files": 1,
                },
            },
            does_not_raise(),
            id="de_2_adsim_hdf5_single_mode---1-frame",
        ),
        pytest.param(
            {
                "num_count": 3,
                "specifications": {
                    "plugin_list": ["image"],
                    "writer_specs": {
                        "hdf": {
                            "args": [
                                {
                                    "type": "apstools.devices_async.ADPathProvider",
                                    "kwargs": {
                                        "filename_provider": {
                                            "type": "apstools.devices_async.ADFilenameProvider",
                                            "kwargs": {"filename": "adsimoa"},
                                        },
                                        "directory_path": IOC_ROOT_PATH,
                                        "directory_uri": (CLIENT_URI),
                                        "create_dir_depth": -5,
                                    },
                                }
                            ],
                            "kwargs": {
                                "file_template": "%s%s_%3.3d.h5",
                                "single_file": True,
                            },
                        }
                    },
                },
                "settings": [
                    {
                        "driver.image_mode": "Single",
                        "driver.num_images": 1,
                        "hdf.compression": "LZ4",
                        "hdf.file_path": str(IOC_ROOT_PATH),
                        "hdf.file_name": f"adsim_test_{uuid4().hex}",
                        "hdf.file_template": "%s%s_%3.3d.h5",
                    },
                ],
                "expected": {
                    "shape": [3, 1, 1024, 1024],
                    "#files": 3,
                },
            },
            does_not_raise(),
            id="de_2_adsim_hdf5_single_mode---3-frames",
        ),
    ],
)
@pytest.mark.asyncio
async def test_awaitable_adsim(config, context):
    """Test async ADSim with Tiled."""
    token = uuid4().hex[:4]

    specifications = {
        "prefix": IOC_AD,
        "name": f"adsimdet_{token}",
    }
    specifications.update(config.get("specifications", {}))
    detector = ad_creator_async(**specifications)

    @plan
    def the_plan():
        for settings in AD_DEFAULT_SETTINGS:
            yield from ad_setup(detector, skip_unknown=True, **settings)
        for settings in config["settings"]:
            yield from ad_setup(detector, **settings)

        yield from bp.count([detector], num=config.get("num_count", 1))

    with context:
        await detector.connect(timeout=5)

        with SimpleTiledServer(readable_storage=[BLUESKY_MOUNT_PATH]) as server:
            catalog = from_uri(server.uri)
            tiled_writer = TiledWriter(catalog, batch_size=1)
            run_engine = RunEngine()
            run_engine.subscribe(tiled_writer)

            files_before = matching_files(BLUESKY_MOUNT_PATH, "*.h5")
            (uid,) = run_engine(the_plan())
            assert uid in catalog
            files_after = matching_files(BLUESKY_MOUNT_PATH, "*.h5")

            run = catalog[uid]
            assert "data_keys" in run.primary.metadata

            data_keys = run.primary.metadata["data_keys"]

            hdf_keys = [key for key in data_keys if key.endswith("-hdf")]
            if not hdf_keys:
                raise KeyError("no HDF data key in data_keys")

            assert hdf_keys == [f"{detector.hdf.name}"]

            data_key = data_keys[hdf_keys[0]]
            assert data_key["external"] == "STREAM:"
            assert data_key["dtype"] == "array"
            x_shape = config["expected"]["shape"]

            dataset = run.primary.read()
            image = dataset[hdf_keys[0]]
            assert image.shape == tuple(x_shape)

            source_uri = data_key["source"]
            assert source_uri.startswith(CLIENT_URI)
            assert source_uri.endswith(".h5")

            client_file = Path(urlparse(source_uri).path)
            assert client_file.exists()
            assert client_file.is_relative_to(BLUESKY_MOUNT_PATH)
            new_files = files_after - files_before
            assert client_file in new_files
            assert len(new_files) == config["expected"]["#files"]


# -----------------------------------------------------------------------------
# :author:    BCDA
# :copyright: (c) 2017-2026, UChicago Argonne, LLC
#
# Distributed under the terms of the Argonne National Laboratory Open Source License.
#
# The full license is in the file LICENSE.txt, distributed with this software.
# -----------------------------------------------------------------------------
