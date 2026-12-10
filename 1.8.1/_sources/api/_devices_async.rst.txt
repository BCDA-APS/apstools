.. _devices_async:

============================
Async Devices (experimental)
============================

Awaitable devices based on the `ophyd-async <https://github.com/bluesky/ophyd-async>`__
library. These devices are separate from the classic :ref:`Ophyd Devices <devices>`
and require installing *apstools* with the ``[async]`` extra.

For complete API details see the :doc:`Full API Reference <autoapi/apstools/index>`.

See the :doc:`Async Device Examples <../examples/async/index>` for runnable
Area Detector examples. Traditional synchronous counterparts are linked from
that page where available.

Devices
-------

* :class:`~apstools.devices_async.aps_machine.ApsMachine` — APS storage-ring machine status and operating parameters.
* :class:`~apstools.devices_async.perkin_elmer.PerkinElmerDetector` — Perkin-Elmer Area Detector support.
* :func:`~apstools.devices_async.area_detector_factory.ad_creator_async` — compose an ophyd-async Area Detector object.

Area Detector Examples
----------------------

A minimal simulated detector can be composed directly in Python::

    from apstools.devices_async import ad_creator_async

    detector = ad_creator_async("ad:", name="detector")

The factory composes and returns a device object. Unlike the classic
``ad_creator()`` infrastructure, it does not create a separate device class;
ophyd-async uses declarative composition rather than dynamically generated
subclasses.

A detector with configurable HDF5 output can specify separate IOC and client
paths::

    from pathlib import PurePath
    from apstools.devices_async import ad_creator_async

    detector = ad_creator_async(
        "ad:",
        name="detector",
        directory_path=PurePath("/tmp/"),
        directory_uri="file://localhost/local/ioc/iocad/tmp/",
    )

The same construction model can be represented by an ``apsbits``-style device
configuration. The following illustrates the declarative shape; nested
``args`` and ``kwargs`` are passed to the configured factory and providers::

    apstools.devices_async.ad_creator_async:
      - name: detector
        prefix: "ad:"
        labels: ["area_detector", "detectors"]
        plugin_list: ["image", "pva", "roi1", "stats1"]
        writer_specs:
          hdf:
            args:
              - type: apstools.devices_async.ADPathProvider
                kwargs:
                  filename_provider:
                    type: apstools.devices_async.ADFilenameProvider
                    kwargs:
                      filename: detector
                  directory_path: "/tmp/"
                  directory_uri: "file://localhost/local/ioc/iocad/tmp/"
                  create_dir_depth: -5
            kwargs:
              file_template: "%s%s_%3.3d.h5"

For more complex detector configurations, use the same pattern to select
plugins, custom writers, custom paths, and detector-specific driver logic.
See the :doc:`generated API reference <autoapi/apstools/devices_async/index>`
for the complete public API.

The ``devices_async`` package is experimental. The ``(experimental)`` label
will be removed when *ophyd-async* becomes a required dependency.
