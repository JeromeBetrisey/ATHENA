#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
@author: Jérôme Bétrisey
This file is part of ATHENA (GNU GPL v3 or later, see LICENSE).

Usage: python3 make_obs_file.py TargetName
       (run in the target folder, i.e. the folder containing TargetName_AIMS/)

Explanation: This code writes the file with the observed frequencies required by
             ATHENA (TargetName-freq-obs.txt, columns: l n freq dfreq) from the
             README file written by AIMS (TargetName_AIMS/README). The frequency
             lines following the header "l n freq dfreq" are copied as they are,
             until the first line that is not a frequency line. If the README gives
             the number of modes, it is compared with the number of copied lines.

"""

#################################################
####  IMPORTS
#################################################

import os
import re
import sys


#################################################
####  DATA
#################################################

PythonScriptName = sys.argv[0]
if len(sys.argv) != 2:
    sys.exit('*** Error: invalid command line -> python3 make_obs_file.py TargetName ***')
target      = sys.argv[1]
readme_path = os.path.join(target+'_AIMS','README')
obs_file    = target+'-freq-obs.txt'

HEADER    = re.compile(r'^\s*l\s+n\s+freq\s+dfreq\s*$')
NB_MODES  = re.compile(r'^\s*Number of modes\s+(\d+)\s*$')


#################################################
####  ROUTINES
#################################################

def error(msg):
    sys.exit('*** Error (make_obs_file.py): '+msg+' ***')


def is_frequency_line(line):
    '''
    True if the line is of the form: l n freq dfreq
    '''
    tmp = line.split()
    if len(tmp) != 4:
        return False
    try:
        int(tmp[0]); int(tmp[1]); float(tmp[2]); float(tmp[3])
    except ValueError:
        return False
    return True


#################################################
####  MAIN
#################################################

if not os.path.isfile(readme_path):
    error('AIMS README not found: '+os.path.abspath(readme_path))

# get observed frequencies from README file of AIMS
frequency_lines = []
nb_modes        = None
with open(readme_path,'r') as f:
    in_block = False
    for line in f:
        if not in_block:
            m = NB_MODES.match(line)
            if m and nb_modes is None:
                nb_modes = int(m.group(1))
            if HEADER.match(line):
                in_block = True
            continue
        if line.strip() == '':
            continue
        if not is_frequency_line(line):
            break
        frequency_lines.append(line if line.endswith('\n') else line+'\n')

if len(frequency_lines) == 0:
    error('no observed frequency found in '+readme_path)
if nb_modes is not None and nb_modes != len(frequency_lines):
    error('{:d} frequencies read but the README announces {:d} modes'.format(len(frequency_lines),nb_modes))

# write file with observed frequencies
with open(obs_file,'w') as f:
    f.writelines(frequency_lines)

# summary
count = {}
for line in frequency_lines:
    l = int(line.split()[0])
    count[l] = count.get(l,0) + 1
print ('-> '+obs_file+' written: '+', '.join('l={:d}: {:d}'.format(l,count[l]) for l in sorted(count))
       +' ({:d} modes)'.format(len(frequency_lines)))
