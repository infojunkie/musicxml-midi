#!/usr/bin/env ./test/libs/bats/bin/bats
load 'libs/bats-support/load'
load 'libs/bats-assert/load'

set -euo pipefail

@test "unroll produces a valid file for repeats" {
  unroll=$(xslt3 -xsl:src/xsl/unroll.xsl -s:test/data/repeats.musicxml)
  echo "$unroll" | xmllint --schema src/xsd/musicxml.xsd --nonet --noout -
}

teardown() {
  if [[ ! -z "${unroll1-}" ]]; then rm -f "$unroll1"; fi
  if [[ ! -z "${unroll2-}" ]]; then rm -f "$unroll2"; fi
}

@test "unroll produces an idempotent file for repeats" {
  unroll1=$(mktemp -u)
  xslt3 -xsl:src/xsl/unroll.xsl -s:test/data/repeats.musicxml -o:"$unroll1"
  unroll2=$(mktemp -u)
  xslt3 -xsl:src/xsl/unroll.xsl -s:"$unroll1" -o:"$unroll2"
  assert $(diff "$unroll1" "$unroll2")
}

@test "unroll maintains implicit state" {
  unroll=$(xslt3 -xsl:src/xsl/unroll.xsl -s:test/data/blue-bag-folly.musicxml)
  echo "$unroll" | xmllint --schema src/xsd/musicxml.xsd --nonet --noout -
  run $(echo "$unroll" | xmllint --xpath "count(//measure[@number='11']//sound[@tempo])" -)
  assert_output --partial '1'
}

@test "unroll with renumbering produces a valid file" {
  unroll=$(xslt3 -xsl:src/xsl/unroll.xsl -s:test/data/salma-ya-salama.musicxml "renumberMeasures=1")
  echo "$unroll" | xmllint --schema src/xsd/musicxml.xsd --nonet --noout -
  run $(echo "$unroll" | xmllint --xpath "count(//measure[@number='1'])" -)
  assert_output --partial '1'
  unroll=$(xslt3 -xsl:src/xsl/unroll.xsl -s:test/data/salma-ya-salama.musicxml "renumberMeasures=0")
  echo "$unroll" | xmllint --schema src/xsd/musicxml.xsd --nonet --noout -
  run $(echo "$unroll" | xmllint --xpath "count(//measure[@number='1'])" -)
  assert_output --partial '2'
}

@test "unroll can identify repeat passes even when source numbers repeat" {
  local score="$BATS_TEST_TMPDIR/ids.musicxml"
  cat > "$score" <<'XML'
<score-partwise version="4.0">
  <part-list><score-part id="P1"><part-name>Test</part-name></score-part></part-list>
  <part id="P1">
    <measure number="3" id="first"><barline location="left"><repeat direction="forward"/></barline></measure>
    <measure number="3"><barline location="right"><repeat direction="backward"/></barline></measure>
  </part>
</score-partwise>
XML
  unroll=$(xslt3 -xsl:src/xsl/unroll.xsl -s:"$score" generateMeasureIds=1 renumberMeasures=1)
  echo "$unroll" | xmllint --schema src/xsd/musicxml.xsd --nonet --noout -
  [ "$(echo "$unroll" | xmllint --xpath 'string(//measure[1]/@id)' -)" = 'm-P1-s1-n3-rend3' ]
  [ "$(echo "$unroll" | xmllint --xpath 'string(//measure[2]/@id)' -)" = 'm-P1-s2-n3-rend4' ]
  [ "$(echo "$unroll" | xmllint --xpath 'string(//measure[3]/@id)' -)" = 'm-P1-s1-n3-rend5' ]
  [ "$(echo "$unroll" | xmllint --xpath 'string(//measure[4]/@id)' -)" = 'm-P1-s2-n3-rend6' ]
}
