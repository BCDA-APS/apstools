.. _api_documentation:

API
===

Ophyd-style support for EPICS & synApps structures (records and databases).

.. toctree::
   :maxdepth: 2
   :glob:
   :hidden:

   _*
   synApps/index
   autoapi/apstools/index

.. icons: https://fonts.google.com/icons
.. grid:: 2

    .. grid-item-card:: :material-regular:`subscriptions;3em` :ref:`callbacks`
      :link: _callbacks
      :link-type: doc

      Receive *documents* from the bluesky RunEngine or a replay.

    .. grid-item-card:: :material-regular:`precision_manufacturing;3em` APS Devices

      * :ref:`classic <devices>` — synchronous Ophyd devices
      * :ref:`async (experimental) <devices_async>` — awaitable devices

    .. grid-item-card:: :material-regular:`save;3em` :ref:`filewriters`

      Write data files during data acquisition (includes
      :class:`~apstools.callbacks.nexus_writer.NXWriter`
      & :class:`~apstools.callbacks.spec_file_writer.SpecWriterCallback2`).

    .. grid-item-card:: :material-regular:`task;3em` :ref:`plans`
      :link: _plans
      :link-type: doc

      Customize your measurement procedures.

    .. grid-item-card:: :material-regular:`support;3em` :ref:`synApps`
      :link: synApps/index
      :link-type: doc

      Ophyd-style support for common EPICS structures, including *synApps*.

    .. grid-item-card:: :material-regular:`plumbing;3em` :ref:`utilities`
      :link: _utils
      :link-type: doc

      Assists measurement, data exploration, and the user experience.

    .. grid-item-card:: :material-regular:`menu_book;3em` `Full API Reference <autoapi/apstools/index.html>`_

      Complete, auto-generated reference for every public module, class,
      function, and constant in *apstools*.
