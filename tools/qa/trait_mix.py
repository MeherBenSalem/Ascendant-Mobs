#!/usr/bin/env python3
"""Server QA for the Thornskin + Warded + Regenerating limit (3.4.1), driven over RCON.

  python3 tools/qa/trait_mix.py --run-dir 26.3/neoforge/runs/server [--port 25575]

Only five traits are left enabled, so before 3.4.1 four rolls on a Remnant gave all three about two times in five.
Rolls 60 Remnant ravagers and checks that every one has four traits and none has all three. A trait list in a command
can still combine them.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from rcon import wait_for  # noqa: E402

MIX = ('thornskin', 'warded', 'regenerating')
LEFT = MIX + ('swift', 'venomous')
FAILURES = []


def check(name, ok, detail=''):
    print(('PASS ' if ok else 'FAIL ') + name + (f'  [{str(detail)[:400]}]' if detail and not ok else ''), flush=True)
    if not ok:
        FAILURES.append(name)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--port', type=int, default=25575)
    ap.add_argument('--run-dir', required=True)
    args = ap.parse_args()
    c = wait_for(args.port).command

    def tagged(*traits):
        """How many ravagers carry all of these traits."""
        tags = ','.join(f'tag=remnant_mobs.trait.{t}' for t in traits)
        found = re.search(r'(\d+)', c(f'execute if entity @e[type=minecraft:ravager{"," if tags else ""}{tags}]'))
        return int(found.group(1)) if found else 0

    traits_file = Path(args.run_dir) / 'config' / 'remnant_mobs' / 'traits.json'
    original = traits_file.read_bytes()
    # The file starts with comment lines; the first trait key to the end is what matters, so write a plain one.
    names = ('vampiric frostbite infernal venomous withering berserk crushing juggernaut thornskin warded regenerating '
             'deflecting swift blinking packleader volatile').split()
    traits_file.write_text(json.dumps({n: {'enabled': n in LEFT} for n in names}))
    try:
        out = c('remnants reload')
        check('reload', 'Reloaded' in out, out)
        c('forceload add 0 0 48 48')
        total = all_three = pairs = 0
        for _ in range(6):
            for i in range(10):
                c(f'execute positioned {4 + 3 * i} 121 20 run remnants spawn minecraft:ravager 50 remnant')
            total += tagged()
            all_three += tagged(*MIX)
            pairs += tagged(MIX[0], MIX[1]) + tagged(MIX[0], MIX[2]) + tagged(MIX[1], MIX[2])
            check('four traits each', tagged('swift', 'venomous') == tagged(), tagged('swift', 'venomous'))
            c('kill @e[type=minecraft:ravager]')
        print(f'INFO {total} Remnant ravagers, {pairs} with two of the three, {all_three} with all three', flush=True)
        check('60 ravagers rolled', total == 60, total)
        check('none has Thornskin, Warded and Regenerating together', all_three == 0, all_three)
        check('two of the three still happens', pairs == 60, pairs)
        c('execute positioned 4 121 20 run remnants spawn minecraft:ravager 50 remnant thornskin warded regenerating')
        check('a command can still combine all three', tagged(*MIX) == 1, tagged(*MIX))
        c('kill @e[type=minecraft:ravager]')
    finally:
        traits_file.write_bytes(original)
        c('remnants reload')
    print(f'{len(FAILURES)} failure(s)' + (': ' + ', '.join(FAILURES) if FAILURES else ''))
    sys.exit(1 if FAILURES else 0)


if __name__ == '__main__':
    main()
