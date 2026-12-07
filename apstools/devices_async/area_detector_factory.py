"""Factories for ophyd-async Area Detector devices."""

from collections.abc import Sequence
from pathlib import PurePath

from ophyd_async.epics import adcore
from ophyd_async.epics import adsimdetector

from .area_detector_writers import writer_factories


def _make_plugins(prefix: str, specs: Sequence[str | dict] | None):
    """Construct standard Area Detector plugins from specifications."""
    if specs is None:
        return {}
    recognized = {
        "image": ("image1:", adcore.NDPluginBaseIO),
        "pva": ("Pva1:", adcore.NDPluginBaseIO),
        "roi1": ("ROI1:", adcore.NDROIIO),
        "roi2": ("ROI2:", adcore.NDROIIO),
        "roi3": ("ROI3:", adcore.NDROIIO),
        "roi4": ("ROI4:", adcore.NDROIIO),
        "roistat1": ("ROIStat1:", adcore.NDROIStatNIO),
        "stats1": ("Stats1:", adcore.NDStatsIO),
    }
    plugins = {}
    for spec in specs:
        if isinstance(spec, str):
            name, options = spec, {}
        elif isinstance(spec, dict) and len(spec) == 1:
            name, options = next(iter(spec.items()))
            if not isinstance(options, dict):
                raise ValueError(f"Malformed plugin specification: {spec!r}")
        else:
            raise ValueError(f"Malformed plugin specification: {spec!r}")
        try:
            suffix, plugin_type = recognized[name]
        except KeyError as exc:
            raise ValueError(f"Unrecognized plugin name: {name!r}") from exc
        options = dict(options)
        suffix = options.pop("suffix", suffix)
        plugin_type = options.pop("type", plugin_type)
        if isinstance(plugin_type, str):
            raise ValueError("Plugin type import paths are not supported yet")
        plugins[name] = plugin_type(prefix + suffix, **options)
    return plugins


def ad_creator_async(
    prefix: str,
    *,
    name: str,
    directory_path: PurePath | None = None,
    directory_uri: str | None = None,
    filename_provider=None,
    driver=None,
    acquire_logic=None,
    trigger_logic=None,
    config_sigs=(),
    plugin_list: Sequence[str | dict] | None = None,
    writer_specs: dict[str, dict] | None = None,
    labels: set[str] | None = None,
):
    """Create an ophyd-async Area Detector device."""
    if not prefix:
        raise ValueError("MUST provide a `prefix` kwarg.")
    if not name:
        raise ValueError("MUST provide a `name` kwarg.")
    if writer_specs is not None and directory_path is None:
        raise ValueError("A directory path is required with writer specifications")
    if plugin_list is None:
        plugin_list = ["image", "pva"]
    if writer_specs is None and directory_path is not None:
        writer_specs = {"hdf": {}}
    if writer_specs is None:
        writer_specs = {}
    if driver is None:
        detector = adsimdetector.SimDetector(
            prefix,
            *writer_factories(
                writer_specs,
                directory_path=directory_path,
                directory_uri=directory_uri,
                filename_provider=filename_provider,
            ),
            plugins=_make_plugins(prefix, plugin_list),
            name=name,
        )
    else:
        if acquire_logic is None or trigger_logic is None:
            raise ValueError("Custom drivers require both acquire_logic and trigger_logic")
        detector = adcore.AreaDetector(
            driver,
            prefix,
            *writer_factories(
                writer_specs or {},
                directory_path=directory_path,
                directory_uri=directory_uri,
                filename_provider=filename_provider,
            ),
            acquire_logic=acquire_logic,
            trigger_logic=trigger_logic,
            plugins=_make_plugins(prefix, plugin_list),
            config_sigs=config_sigs,
            name=name,
        )
    if labels is not None:
        detector._ophyd_labels_ = set(labels)
    return detector
