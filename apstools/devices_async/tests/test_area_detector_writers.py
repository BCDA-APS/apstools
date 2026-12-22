"""Tests for ophyd-async Area Detector writer support."""

import asyncio
from contextlib import nullcontext as does_not_raise
from datetime import datetime
from pathlib import PurePath
from pathlib import PureWindowsPath
from types import SimpleNamespace

import pytest
from ophyd_async.core import PathInfo
from ophyd_async.core import StreamResourceInfo
from ophyd_async.epics.adcore._data_logic import ADFileWriteMode

from .. import area_detector_writers
from ..area_detector_providers import ADFilenameProvider
from ..area_detector_providers import ADPathProvider
from ..area_detector_writers import BlockingHDF5IO
from ..area_detector_writers import ConfigurableHDFDataLogic
from ..area_detector_writers import SingleFileHDF5IO
from ..area_detector_writers import SingleFileHDFDataLogic
from ..area_detector_writers import SingleFileHDFDataProvider
from ..area_detector_writers import hdf
from ..area_detector_writers import jpeg
from ..area_detector_writers import prepare_file_paths
from ..area_detector_writers import reroot_path_uri
from ..area_detector_writers import substitute_area_detector_date_tokens
from ..area_detector_writers import tiff

CLIENT_URI_ROOT = "file://localhost/client/"


class FakeSignal:
    """Minimal async signal for writer configuration tests."""

    def __init__(self, value=None, name="signal"):
        self.value = value
        self.name = name
        self.set_values = []
        self.callback = None

    def subscribe(self, callback):
        self.callback = callback
        if self.value is not None:
            callback({self.name: {"value": self.value}})

    async def get_value(self, cached=False):
        return self.value

    async def set(self, value):
        self.set_values.append(value)
        self.value = value
        if self.callback is not None:
            self.callback({self.name: {"value": value}})


class FakePathProvider:
    """Return a fixed IOC/client path for writer tests."""

    configured_directory_path = PurePath("/tmp/example")

    def __call__(self, datakey_name):
        return SimpleNamespace(
            directory_path=PurePath("/tmp/example"),
            directory_uri=f"{CLIENT_URI_ROOT}tmp/example/",
            filename="single",
            create_dir_depth=-5,
        )


@pytest.mark.parametrize(
    "parms, context",
    [
        pytest.param(
            {
                "ioc_path": "/tmp/example/2026/10/26",
                "ioc_root": "/tmp/example",
                "client_uri": f"{CLIENT_URI_ROOT}tmp/example/",
                "expected": f"{CLIENT_URI_ROOT}tmp/example/2026/10/26/",
            },
            does_not_raise(),
            id="map nested IOC path",
        ),
        pytest.param(
            {
                "ioc_path": "/other/example",
                "ioc_root": "/tmp/example",
                "client_uri": f"{CLIENT_URI_ROOT}tmp/example/",
            },
            pytest.raises(ValueError, match="is not below root"),
            id="reject path outside root",
        ),
    ],
)
def test_reroot_path_uri(parms, context):
    with context:
        result = reroot_path_uri(parms["ioc_path"], parms["ioc_root"], parms["client_uri"])
        assert result == parms["expected"]


def test_custom_template_formats_mapped_resource_uri():
    """Format a custom file template after mapping the IOC path."""
    file_uri = reroot_path_uri(
        "/tmp/example/2026/10/26",
        "/tmp/example",
        f"{CLIENT_URI_ROOT}tmp/example/",
    )
    resource_uri = "%s%s_%3.3d.h5" % (file_uri, "adsimoa", 8)
    assert resource_uri == f"{CLIENT_URI_ROOT}tmp/example/2026/10/26/adsimoa_008.h5"


@pytest.mark.parametrize(
    "parms, context",
    [
        pytest.param(
            {"path": "images/%Y/%m/%D", "expected": "images/2026/02/03"},
            does_not_raise(),
            id="replace date tokens",
        ),
        pytest.param(
            {"path": "images/current", "expected": "images/current"},
            does_not_raise(),
            id="leave paths without tokens unchanged",
        ),
    ],
)
def test_substitute_area_detector_date_tokens(parms, context):
    with context:
        result = substitute_area_detector_date_tokens(parms["path"], datetime(2026, 2, 3))
        assert result == parms["expected"]


@pytest.mark.parametrize(
    "parms, context",
    [
        pytest.param(
            {"client_uri": "client/data/"},
            pytest.raises(ValueError, match="scheme and host"),
            id="relative URI",
        ),
        pytest.param(
            {"client_uri": "file:///client/data/"},
            pytest.raises(ValueError, match="scheme and host"),
            id="missing host",
        ),
    ],
)
def test_reroot_path_uri_requires_absolute_client_uri(parms, context):
    with context:
        reroot_path_uri("/tmp/example/image", "/tmp/example", parms["client_uri"])


def test_prepare_unbounded_configures_custom_writer(monkeypatch):
    """Configure the writer and resource URI for an unbounded HDF stream."""
    template = "%s%s_%3.3d.h5"
    path_info = PathInfo(
        directory_path=PurePath("/tmp/example/2026/10/26"),
        filename="adsimoa",
        directory_uri=f"{CLIENT_URI_ROOT}tmp/example/",
    )

    class FakePath:
        configured_directory_path = PurePath("/tmp/example")

        async def update(self):
            return None

        def __call__(self, datakey_name):
            return path_info

    writer = SimpleNamespace(
        num_frames_chunks=FakeSignal(1),
        file_template=FakeSignal(""),
        file_number=FakeSignal(8),
        chunk_size_auto=FakeSignal(),
        num_extra_dims=FakeSignal(),
        lazy_open=FakeSignal(),
        swmr_mode=FakeSignal(),
        xml_file_name=FakeSignal(),
        compression=FakeSignal(),
        enable_callbacks=FakeSignal(),
        create_directory=FakeSignal(),
        file_path=FakeSignal(),
        file_name=FakeSignal(),
        auto_increment=FakeSignal(),
        file_write_mode=FakeSignal(),
        file_path_exists=FakeSignal(True),
        num_capture=FakeSignal(),
        capture=FakeSignal(),
        num_captured=FakeSignal(),
        flush_now=FakeSignal(),
    )

    async def fake_set_and_wait_for_value(signal, value, wait_for_set_completion):
        await signal.set(value)

    async def fake_get_ndarray_resource_info(**kwargs):
        return StreamResourceInfo(
            data_key="adsimdet-hdf",
            shape=(1, 1024, 1024),
            chunk_shape=(1, 1024, 1024),
            dtype_numpy="|u1",
            parameters={"dataset": "/entry/data/data"},
        )

    monkeypatch.setattr(area_detector_writers, "set_and_wait_for_value", fake_set_and_wait_for_value)
    monkeypatch.setattr(area_detector_writers, "get_ndarray_resource_info", fake_get_ndarray_resource_info)
    monkeypatch.setattr(
        area_detector_writers,
        "get_ndattribute_dtype_source",
        lambda *_args: asyncio.sleep(0, result={}),
    )

    logic = ConfigurableHDFDataLogic(
        array_description=object(),
        path_provider=FakePath(),
        writer=writer,
        file_template=template,
    )
    provider = asyncio.run(logic.prepare_unbounded("adsimdet-hdf"))

    assert writer.file_template.set_values == [template]
    assert writer.compression.set_values == [area_detector_writers.NDFileHDF5Compression.LZ4]
    assert writer.file_path.set_values == ["/tmp/example/2026/10/26/"]
    assert writer.file_name.set_values == ["adsimoa"]
    assert writer.file_write_mode.set_values == [ADFileWriteMode.STREAM]
    assert writer.num_capture.set_values == [0]
    assert writer.capture.set_values == [True]
    assert provider.uri == f"{CLIENT_URI_ROOT}tmp/example/2026/10/26/adsimoa_008.h5"


@pytest.mark.parametrize(
    "parms, context",
    [
        pytest.param(
            {"initial_counter": 0, "final_counter": 1},
            does_not_raise(),
            id="counter starts at zero",
        ),
        pytest.param(
            {"initial_counter": 7, "final_counter": 8},
            does_not_raise(),
            id="counter starts above zero",
        ),
    ],
)
def test_single_file_logic_captures_array_counter_baseline(parms, context, monkeypatch):
    """Capture the array counter when preparing the data provider."""
    with context:
        path_info = PathInfo(
            directory_path=PurePath("/tmp/example"),
            filename="adsim_single",
            directory_uri=f"{CLIENT_URI_ROOT}tmp/example/",
        )

        class FakePath:
            configured_directory_path = PurePath("/tmp/example")

            def __call__(self, datakey_name):
                return path_info

        array_counter = FakeSignal(parms["initial_counter"], name="array_counter")
        signals = {
            name: FakeSignal()
            for name in (
                "chunk_size_auto",
                "num_extra_dims",
                "lazy_open",
                "swmr_mode",
                "xml_file_name",
                "compression",
                "enable_callbacks",
                "auto_save",
                "blocking_callbacks",
                "create_directory",
                "file_path",
                "file_name",
                "file_template",
                "auto_increment",
                "file_write_mode",
                "file_path_exists",
                "file_number",
                "num_capture",
            )
        }
        signals["file_template"].value = "%s%s_%3.3d.h5"
        signals["file_number"].value = 8
        signals["file_path_exists"].value = True
        writer = SimpleNamespace(
            **signals,
            parent=SimpleNamespace(driver=SimpleNamespace(array_counter=array_counter)),
        )

        async def fake_get_ndarray_resource_info(**kwargs):
            return StreamResourceInfo(
                data_key="adsimdet-hdf",
                shape=(1024, 1024),
                chunk_shape=(1, 1024, 1024),
                dtype_numpy="|u1",
                parameters={"dataset": "/entry/data/data"},
            )

        monkeypatch.setattr(area_detector_writers, "get_ndarray_resource_info", fake_get_ndarray_resource_info)

        logic = SingleFileHDFDataLogic(
            array_description=object(),
            path_provider=FakePath(),
            writer=writer,
            driver=writer.parent.driver,
        )
        provider = asyncio.run(logic.prepare_unbounded("adsimdet-hdf"))

        assert provider.initial_collections_written == parms["initial_counter"]

        async def collect_docs():
            return [doc async for doc in provider.make_stream_docs(parms["final_counter"], 1)]

        docs = asyncio.run(collect_docs())
        resources = [doc for name, doc in docs if name == "stream_resource"]
        assert [doc["uri"] for doc in resources] == [f"{CLIENT_URI_ROOT}tmp/example/adsim_single_008.h5"]


@pytest.mark.parametrize(
    "parms, context",
    [
        pytest.param(
            {"single_file": False, "expected_logic": ConfigurableHDFDataLogic},
            does_not_raise(),
            id="stream HDF5 logic",
        ),
        pytest.param(
            {"single_file": True, "expected_logic": SingleFileHDFDataLogic},
            does_not_raise(),
            id="single-file HDF5 logic",
        ),
    ],
)
def test_hdf_factory_selects_data_logic(parms, context):
    with context:
        factory = hdf(
            FakePathProvider(),
            file_template="%s%s_%3.3d.h5",
            single_file=parms["single_file"],
        )
        driver = SimpleNamespace(
            array_size_y=object(),
            array_size_x=object(),
            data_type=object(),
            color_mode=object(),
        )

        writer, logic = factory("ad:", driver, [])

        assert isinstance(writer, BlockingHDF5IO if not parms["single_file"] else SingleFileHDF5IO)
        assert isinstance(logic, parms["expected_logic"])


def test_prepare_file_paths_supports_single_mode_without_capture():
    """Configure single mode without setting the stream capture count."""
    writer = SimpleNamespace(
        create_directory=FakeSignal(),
        file_path=FakeSignal(),
        file_name=FakeSignal(),
        file_template=FakeSignal(),
        auto_increment=FakeSignal(),
        file_write_mode=FakeSignal(),
        file_path_exists=FakeSignal(True),
        num_capture=FakeSignal(),
    )
    asyncio.run(
        prepare_file_paths(
            FakePathProvider()("det-hdf"),
            "%s%s_%3.3d.h5",
            writer,
            file_write_mode=ADFileWriteMode.SINGLE,
            capture=False,
        )
    )
    assert writer.file_write_mode.set_values == [ADFileWriteMode.SINGLE]
    assert writer.num_capture.set_values == []


@pytest.mark.parametrize(
    "parms, context",
    [
        pytest.param(
            {"directory_path": PureWindowsPath("C:/images"), "exists": True},
            does_not_raise(),
            id="Windows path",
        ),
        pytest.param(
            {"directory_path": PurePath("/tmp/example"), "exists": False},
            pytest.raises(FileNotFoundError, match="doesn't exist"),
            id="missing output path",
        ),
    ],
)
def test_prepare_file_paths_path_variants(parms, context):
    with context:
        writer = SimpleNamespace(
            create_directory=FakeSignal(),
            file_path=FakeSignal(),
            file_name=FakeSignal(),
            file_template=FakeSignal(),
            auto_increment=FakeSignal(),
            file_write_mode=FakeSignal(),
            file_path_exists=FakeSignal(parms["exists"]),
            num_capture=FakeSignal(),
        )
        path_info = PathInfo(
            directory_path=parms["directory_path"],
            filename="image",
            directory_uri="file://localhost/images/",
            create_dir_depth=-5,
        )

        asyncio.run(prepare_file_paths(path_info, "%s%s.h5", writer))

        expected_path = (
            "C:\\images\\" if isinstance(path_info.directory_path, PureWindowsPath) else "/tmp/example/"
        )
        assert writer.file_path.set_values == [expected_path]


@pytest.mark.parametrize(
    "parms",
    [
        pytest.param(
            {"initial_collections_written": 0, "collections_written": 2},
            id="counter starts at zero",
        ),
        pytest.param(
            {"initial_collections_written": 3, "collections_written": 5},
            id="counter starts above zero",
        ),
    ],
)
def test_single_file_provider_emits_one_resource_per_frame(parms):
    """Emit resources only for frames written during this acquisition."""
    writer = SimpleNamespace(
        name="writer",
        full_file_name=FakeSignal("/tmp/old.h5", name="full_file_name"),
        parent=SimpleNamespace(driver=SimpleNamespace(array_counter=FakeSignal(0))),
    )
    resource = StreamResourceInfo(
        data_key="det-hdf",
        shape=(1024, 1024),
        chunk_shape=(1, 1024, 1024),
        dtype_numpy="|u1",
        parameters={"dataset": "/entry/data/data"},
    )
    provider = SingleFileHDFDataProvider(
        uri_factory=lambda number: f"file:///tmp/single_{number:03d}.h5",
        resources=[resource],
        writer=writer,
        first_file_number=8,
        initial_collections_written=parms["initial_collections_written"],
    )

    async def collect_docs():
        return [doc async for doc in provider.make_stream_docs(parms["collections_written"], 1)]

    docs = asyncio.run(collect_docs())
    resources = [doc for name, doc in docs if name == "stream_resource"]
    assert [doc["uri"] for doc in resources] == [f"file:///tmp/single_{number:03d}.h5" for number in range(8, 10)]


@pytest.mark.parametrize(
    "parms, context",
    [
        pytest.param({"collections_per_event": 1}, does_not_raise(), id="one frame per event"),
        pytest.param(
            {"collections_per_event": 2},
            pytest.raises(ValueError, match="one frame"),
            id="reject multiple frames per event",
        ),
    ],
)
def test_single_file_provider_datakeys_and_frame_validation(parms, context):
    with context:
        collections_per_event = parms["collections_per_event"]
        writer = SimpleNamespace(
            parent=SimpleNamespace(driver=SimpleNamespace(array_counter=FakeSignal(0))),
        )
        resource = StreamResourceInfo(
            data_key="det-hdf",
            shape=(2, 3),
            chunk_shape=(1, 2, 3),
            dtype_numpy="|u1",
            parameters={},
        )
        provider = SingleFileHDFDataProvider(
            uri_factory=lambda number: f"file:///tmp/single_{number}.h5",
            resources=[resource],
            writer=writer,
            first_file_number=4,
        )

        async def make_datakeys():
            return await provider.make_datakeys(collections_per_event)

        assert asyncio.run(make_datakeys())["det-hdf"]["shape"] == [collections_per_event, 2, 3]

        async def collect_docs():
            return [doc async for doc in provider.make_stream_docs(1, collections_per_event)]

        if collections_per_event != 1:
            asyncio.run(collect_docs())


@pytest.mark.parametrize(
    "parms, context",
    [
        pytest.param(
            {"factory": jpeg, "extension": ".jpg", "mimetype": "image/jpeg"},
            does_not_raise(),
            id="JPEG defaults",
        ),
        pytest.param(
            {"factory": tiff, "extension": ".tiff", "mimetype": "image/tiff"},
            does_not_raise(),
            id="TIFF defaults",
        ),
    ],
)
def test_multipart_factory_defaults(parms, context):
    with context:
        factory = parms["factory"](FakePathProvider())

        assert factory.extension == parms["extension"]
        assert factory.mimetype.endswith(parms["mimetype"])


@pytest.mark.parametrize(
    "parms, context",
    [
        pytest.param(
            {"description": object(), "logic_factory": True},
            does_not_raise(),
            id="callable description and custom logic",
        ),
        pytest.param(
            {"description": object(), "logic_factory": False},
            does_not_raise(),
            id="fixed description and default HDF logic",
        ),
    ],
)
def test_writer_factory_description_and_logic_selection(parms, context):
    with context:
        calls = []

        def make_description(driver):
            calls.append(driver)
            return parms["description"]

        factory = hdf(
            FakePathProvider(),
            array_description=make_description if parms["logic_factory"] else parms["description"],
        )
        if parms["logic_factory"]:
            factory.data_logic_factory = lambda writer, array_description, driver, plugins, file_template: (
                SimpleNamespace(writer=writer, array_description=array_description, driver=driver)
            )
        driver = SimpleNamespace(
            array_size_y=object(),
            array_size_x=object(),
            data_type=object(),
            color_mode=object(),
        )

        writer, logic = factory("ad:", driver, [])

        if parms["logic_factory"]:
            assert calls == [driver]
            assert logic.array_description is parms["description"]
            assert logic.writer is writer
        else:
            assert calls == []
            assert isinstance(logic, ConfigurableHDFDataLogic)


@pytest.mark.parametrize(
    "parms, context",
    [
        pytest.param(
            {"pv_value": "new_image", "fallback": "old_image", "expected": "new_image"},
            does_not_raise(),
            id="update filename from PV",
        ),
        pytest.param(
            {"pv_value": "", "fallback": "old_image", "expected": "old_image"},
            does_not_raise(),
            id="retain cached filename when PV is empty",
        ),
        pytest.param(
            {"pv_value": "", "fallback": None},
            pytest.raises(ValueError, match="FileName PV is empty"),
            id="reject empty filename without fallback",
        ),
    ],
)
def test_filename_provider_update(parms, context):
    with context:
        writer = SimpleNamespace(file_name=FakeSignal(parms["pv_value"]))
        provider = ADFilenameProvider(writer=writer, filename=parms["fallback"])
        assert asyncio.run(provider.update()) == parms["expected"]


@pytest.mark.parametrize(
    "operation, context",
    [
        pytest.param("update", pytest.raises(RuntimeError), id="update requires writer"),
        pytest.param("call", pytest.raises(ValueError), id="call requires filename"),
    ],
)
def test_filename_provider_without_writer(operation, context):
    with context:
        provider = ADFilenameProvider()
        if operation == "update":
            asyncio.run(provider.update())
        else:
            provider()


@pytest.mark.parametrize(
    "parms, context",
    [
        pytest.param({"filename": "image", "pv_value": "updated"}, does_not_raise(), id="bind writer"),
    ],
)
def test_filename_provider_binds_writer(parms, context):
    with context:
        provider = ADFilenameProvider(filename=parms["filename"])
        writer = SimpleNamespace(file_name=FakeSignal(parms["pv_value"]))

        provider.bind_writer(writer)

        assert asyncio.run(provider.update()) == parms["pv_value"]


@pytest.mark.parametrize(
    "parms, context",
    [
        pytest.param(
            {"directory_path": PurePath("/tmp"), "directory_uri": "file://localhost/client/"},
            does_not_raise(),
            id="configured path provider",
        ),
        pytest.param(
            {"directory_path": None, "directory_uri": "file://localhost/client/"},
            does_not_raise(),
            id="path provider with deferred path",
        ),
    ],
)
def test_path_provider(parms, context):
    with context:
        provider = ADPathProvider(
            filename_provider=ADFilenameProvider(filename="image"),
            directory_path=parms["directory_path"],
            directory_uri=parms["directory_uri"],
        )
        if parms["directory_path"] is not None:
            provider.bind_writer(SimpleNamespace())
            assert provider().filename == "image"


@pytest.mark.parametrize(
    "operation, context",
    [
        pytest.param("update", pytest.raises(RuntimeError), id="update requires writer"),
        pytest.param("call", pytest.raises(RuntimeError), id="call requires writer"),
    ],
)
def test_path_provider_without_writer(operation, context):
    with context:
        provider = ADPathProvider(filename_provider=ADFilenameProvider(filename="image"))
        if operation == "update":
            asyncio.run(provider.update())
        else:
            provider()


@pytest.mark.parametrize(
    "parms, context",
    [
        pytest.param(
            {"file_path": "/tmp/new", "file_name": "new_image"},
            does_not_raise(),
            id="update path and filename",
        ),
        pytest.param(
            {"file_path": "", "file_name": "image"},
            pytest.raises(ValueError, match="FilePath PV is empty"),
            id="reject empty path without cached value",
        ),
    ],
)
def test_path_provider_update(parms, context):
    with context:
        writer = SimpleNamespace(
            file_path=FakeSignal(parms["file_path"]),
            file_name=FakeSignal(parms["file_name"]),
        )
        provider = ADPathProvider(
            writer=writer,
            filename_provider=ADFilenameProvider(filename="image"),
            directory_uri="file://localhost/client/",
        )

        path_info = asyncio.run(provider.update())

        assert path_info.directory_path == PurePath(parms["file_path"])
        assert path_info.filename == parms["file_name"]
        assert path_info.directory_uri == "file://localhost/client/"


# -----------------------------------------------------------------------------
# :author:    BCDA
# :copyright: (c) 2017-2026, UChicago Argonne, LLC
#
# Distributed under the terms of the Argonne National Laboratory Open Source License.
#
# The full license is in the file LICENSE.txt, distributed with this software.
# -----------------------------------------------------------------------------
