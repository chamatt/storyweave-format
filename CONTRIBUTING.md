# Contributing

Use an issue for interoperability questions, ambiguities, and extension proposals.
Include the spec tag, writer/reader version, expected behavior and a minimal,
redistributable reproduction. Do not attach private books or account data.

For behavior changes, open a PR with the normative text, schema delta (if relevant),
positive and negative vectors, and a compatibility analysis for existing readers.
Existing mandatory semantics do not change within a file format version; breaking
changes need a new integer format version. Optional fields must be safe to ignore.

Maintainers review proposals in public, record the disposition, and publish tagged
drafts with changelogs. Stable claims require independent interoperability results.
Contributions are accepted under the same Apache-2.0 license; only submit material
you have rights to contribute.
