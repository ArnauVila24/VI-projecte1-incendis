#!/usr/bin/env bash
# Converts every .txt station file in a folder into a .csv.
#
# For each file:
#   - metadata lines (before the header) are parsed for station name, X, Y, Z
#   - the header row is the first line that has tab-separated columns,
#     whatever those columns are (months, seasons, anything)
#   - every data row is written with its own columns kept as they are,
#     prefixed by: station,x_utm31,y_utm31,z_m
#
# Handles: UTF-8 BOM, Windows line endings, Latin-1 encoded files, decimal
# commas (12,5 -> 12.5), trailing tabs, short rows (padded), and quotes any
# field containing a comma or a quote.
# Problems are reported on stderr as "WARNING file:line: ..." and in
# conversion_warnings.log (in the output folder).
#
# Usage: ./txt2csv.sh [input_folder] [output_folder]
#   input_folder  defaults to the current directory
#   output_folder defaults to the input folder

set -euo pipefail

in_dir="${1:-.}"
out_dir="${2:-$in_dir}"
mkdir -p "$out_dir"
log="$out_dir/conversion_warnings.log"
: > "$log"

shopt -s nullglob
files=("$in_dir"/*.txt)
[ ${#files[@]} -gt 0 ] || { echo "No .txt files found in $in_dir"; exit 1; }

count=0
skipped=0
for f in "${files[@]}"; do
  out="$out_dir/$(basename "${f%.txt}").csv"

  # Normalise encoding (Latin-1 -> UTF-8 if the file is not valid UTF-8) and drop BOM
  if iconv -f UTF-8 -t UTF-8 "$f" >/dev/null 2>&1; then
    src=(cat "$f")
  else
    echo "NOTE $(basename "$f"): not valid UTF-8, read as ISO-8859-1" | tee -a "$log" >&2
    src=(iconv -f ISO-8859-1 -t UTF-8 "$f")
  fi

  "${src[@]}" | sed '1s/^\xEF\xBB\xBF//' | awk -v file="$(basename "$f")" -v LOG="$log" '
    BEGIN { FS = "\t" }
    { sub(/\r$/, "") }

    function trim(s) { gsub(/^[ \t]+|[ \t]+$/, "", s); return s }

    # CSV-safe field: decimal comma -> dot, quote if it has a comma or quote
    function q(s) {
      s = trim(s)
      if (s ~ /^-?[0-9]+,[0-9]+$/) { sub(",", ".", s); return s }
      if (s ~ /[",]/) { gsub(/"/, "\"\"", s); return "\"" s "\"" }
      return s
    }

    # numeric metadata value: text after the colon, first token, decimal comma fixed
    function numval(line,   v, a) {
      v = line; sub(/^[^:]*:/, "", v); v = trim(v)
      split(v, a, /[ \t]+/); v = a[1]
      if (v ~ /^-?[0-9]+,[0-9]+$/) sub(",", ".", v)
      return v
    }

    function warn(msg) { print "WARNING " file ":" NR ": " msg > "/dev/stderr"; print "WARNING " file ":" NR ": " msg >> LOG }

    !found {
      if (NF < 2) {                                   # metadata line
        if (index($0, ":") == 0) next
        key = tolower(trim(substr($0, 1, index($0, ":") - 1)))
        if (key ~ /^nom/) {
          v = $0; sub(/^[^:]*:/, "", v); v = trim(v)
          gsub(/"/, "\"\"", v); station = "\"" v "\""
        }
        else if (key ~ /^x([ \t]|$)/) x = numval($0)
        else if (key ~ /^y([ \t]|$)/) y = numval($0)
        else if (key ~ /^z([ \t]|$)/) z = numval($0)
        next
      }
      # header row
      found = 1
      hn = NF; while (hn > 1 && trim($hn) == "") hn--
      if (station == "") warn("station name not found")
      if (x == "")       warn("X not found")
      if (y == "")       warn("Y not found")
      if (z == "")       warn("Z not found")
      line = "station,x_utm31,y_utm31,z_m"
      for (i = 1; i <= hn; i++) line = line "," q($i)
      print line
      prefix = station "," x "," y "," z
      next
    }

    /^[ \t]*$/ { next }                                # blank line

    {
      n = NF; while (n > 1 && trim($n) == "") n--
      if (n == 1 && hn > 1) { warn("line without tab-separated values skipped: " substr($0, 1, 40)); next }
      if (n > hn) warn("row has " n " fields, header has " hn)
      m = (n > hn) ? n : hn
      line = prefix
      for (i = 1; i <= m; i++) line = line "," q($i)
      print line
    }
  ' > "$out"

  if [ ! -s "$out" ]; then
    echo "WARNING $(basename "$f"): no header row (tab-separated columns) found, skipped" | tee -a "$log" >&2
    rm -f "$out"
    skipped=$((skipped + 1))
    continue
  fi

  count=$((count + 1))
done

echo "Converted $count file(s) into $out_dir ($skipped skipped)"
if [ -s "$log" ]; then echo "Warnings saved in $log"; else rm -f "$log"; fi
