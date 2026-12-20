# nix/toml.nix — shared flat TOML encoder for the NixOS and Home Manager modules.
#
# The module config files contain only top-level scalars, booleans, numbers
# and lists of strings.  `_apply_layer` in paper_handler.config ignores unknown
# keys, so this covers every shape the modules write without pulling in a
# general TOML generator.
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
  encode =
    attrs:
    let
      names = lib.attrNames attrs;
    in
    lib.concatMapStrings (name: "${name} = ${value attrs.${name}}\n") names;
}
