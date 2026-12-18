# Proposed media type and file associations

This is an implementer note, not a registration. The proposed type is
`application/vnd.storyweave+zip` with no required parameters. Dispatch on the
manifest's `formatVersion` and `mode`, not on an HTTP parameter or the extension.

- Extensions: `.storyweave` and `.swtrack`. Binary ZIP payload using STORE or
  DEFLATE. A generic ZIP signature alone is not sufficient for identification.
- Apple type identifiers proposed by the format: `com.storyweave.bundle` and
  `com.storyweave.track`; both conform to `public.zip-archive`. Third-party
  apps should normally import the identifier rather than export conflicting definitions.
- No platform-specific networking requirements. See [Security](SECURITY.md) and
  the [manifest and archive specification](storyweave-format-v2.md).
- Registration is separate from publication; see [RFC 6838](https://www.rfc-editor.org/rfc/rfc6838)
  and [RFC 6839](https://www.rfc-editor.org/rfc/rfc6839).
