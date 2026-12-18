# nix/toml-config.nix — flat TOML encoding shared by the NixOS and Home Manager
# modules.  The CLI config schema is deliberately flat: top-level scalars or
# lists of strings, so this replaces `pkgs.formats` (which has no TOML
# generator) without pulling in a larger serialiser.
{ lib }:

let
  escape =
    s:
    builtins.replaceStrings [ "\\" ''"'' "\n" "\t" ] [ "\\\\" ''\"'' "\\n" "\\t" ] (toString s);

  value =
    v:
    if builtins.isBool v then
      (if v then "true" else "false")
    else if builtins.isInt v || builtins.isFloat v then
      toString v
    else if builtins.isList v then
      "[${builtins.concatStringsSep ", " (map (e: ''"${escape e}"'') v)}]"
    else
      ''"${escape v}"'';
in
{
  inherit escape value;

  # Render a flat attrset as TOML text: one `key = value` line per entry.
  render =
    attrs:
    lib.concatMapStrings (name: "${name} = ${value attrs.${name}}\n") (lib.attrNames attrs);
}
