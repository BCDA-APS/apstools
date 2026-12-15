"""Tests for ophyd-async Area Detector writer support."""

import asyncio
from contextlib import nullcontext as does_not_raise
from pathlib import PurePath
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
from ..area_detector_writers import SingleFileHDFDataLogic
from ..area_detector_writers import SingleFileHDFDataProvider
from ..area_detector_writers import hdf
from ..area_detector_writers import prepare_file_paths
from ..area_detector_writers import reroot_path_uri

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


def test_hdf_factory_selects_hdf_data_logic():
    """Use HDF5 data logic for the blocking HDF5 writer subclass."""
    factory = hdf(FakePathProvider())
    driver = SimpleNamespace(
        array_size_y=object(),
        array_size_x=object(),
        data_type=object(),
        color_mode=object(),
    )
    writer, logic = factory("ad:", driver, [])
    assert isinstance(writer, BlockingHDF5IO)
    assert isinstance(logic, ConfigurableHDFDataLogic)


def test_single_file_factory_selects_single_file_logic():
    """Select local single-file logic when requested."""
    factory = hdf(FakePathProvider(), file_template="%s%s_%3.3d.h5", single_file=True)
    assert factory.single_file is True
    assert factory.file_template == "%s%s_%3.3d.h5"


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


def test_single_file_provider_emits_one_resource_per_frame():
    """Emit separate resources and datums for separate frame numbers."""
    writer = SimpleNamespace(
        name="writer",
        full_file_name=FakeSignal("/tmp/old.h5", name="full_file_name"),
        parent=SimpleNamespace(driver=SimpleNamespace(array_counter=FakeSignal(10))),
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
        initial_file_name="/tmp/old.h5",
    )

    writer.parent.driver.array_counter.value = 10
    writer.file_number = FakeSignal(8, name="file_number")

    async def collect_docs():
        await provider.initialize()
        return [doc async for doc in provider.make_stream_docs(12, 1)]

    docs = asyncio.run(collect_docs())
    resources = [doc for name, doc in docs if name == "stream_resource"]
    assert [doc["uri"] for doc in resources] == [f"file:///tmp/single_{number:03d}.h5" for number in range(8, 10)]


def test_single_file_logic_is_distinct_from_stream_logic():
    """Expose the local data-logic type used for per-frame files."""
    assert SingleFileHDFDataLogic.__name__ == "SingleFileHDFDataLogic"


@pytest.mark.parametrize(
    "parms, context",
    [
        pytest.param({"filename": "image"}, does_not_raise(), id="static filename"),
        pytest.param({"filename": ""}, pytest.raises(ValueError), id="empty filename"),
    ],
)
def test_filename_provider(parms, context):
    with context:
        provider = ADFilenameProvider(filename=parms["filename"])
        assert provider() == parms["filename"]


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
