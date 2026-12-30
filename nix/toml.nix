# Shared flat-TOML renderer for the NixOS and Home Manager modules.
#
# Hand-rolled rather than `pkgs.formats` (which has no `toml` generator) and
# deliberately flat: every key the CLI reads is a top-level scalar or a list
# of strings, and `_apply_layer` ignores unknown keys anyway.
{ lib }:

let
  escape = s: builtins.replaceStrings [ "\\" ''"'' "\n" "\t" ] [ "\\\\" ''\"'' "\\n" "\\t" ] (toString s);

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
  render =
    attrs:
    lib.concatMapStrings (name: "${name} = ${value attrs.${name}}\n") (lib.attrNames attrs);
}
