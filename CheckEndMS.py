#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
@author: Jérôme Bétrisey
This file is part of ATHENA (GNU GPL v3 or later, see LICENSE).

Usage: python3 CheckEndMS.py ModelName [AgeTolerance]
       (run in the folder of the CLES sequence)

Explanation: This code checks that a CLES sequence (version 19.2, Scuflaire et al. 2008)
             ended correctly. Only the beginning and the end of the .log file are read.
             A sequence ended normally if one of the last lines of the log contains:
               - the message of the early stop at the end of the MS
                 ("I have reached the end of the MS"), or
               - the final line of CLES ("age= ... Xc= ...").
             In the second case, the final age is compared with MaxAge (header of the
             log, otherwise cmd file): the relative difference must be smaller than
             AgeTolerance (default 0.001). This check is required since CLES writes an
             "age=" line after each model, so such a line can also precede a crash.
             In case of error, the last lines of the log (usually the CLES error
             message) are printed.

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
ModelName        = sys.argv[1]
AgeTolerance     = float(sys.argv[2]) if len(sys.argv) > 2 else 1e-3
LogFile          = ModelName+'-cles.log'
CmdFile          = ModelName+'.cmd'

NBYTES     = 4096  # number of bytes read at the beginning/end of the log file
NLAST      = 10    # number of last lines in which the stop messages are searched
EARLY_STOP = re.compile(r'I have reached the end of the MS')
NORMAL_END = re.compile(r'^\s*age=\s*([-+\d.]+[dDeE][-+]?\d+)\s+Xc=')
MAX_AGE    = re.compile(r'^\s*MaxAge\s*=\s*([-+\d.]+(?:[dDeE][-+]?\d+)?)')


#################################################
####  ROUTINES
#################################################

def read_bytes(path,from_end):
    with open(path,'rb') as f:
        if from_end:
            f.seek(0,os.SEEK_END)
            f.seek(max(0,f.tell()-NBYTES))
        return f.read(NBYTES).decode('ISO-8859-1').splitlines()


def fortran_float(s):
    return float(s.replace('d','e').replace('D','e'))


def get_max_age():
    # MaxAge used by CLES: header of the log, otherwise cmd file
    sources = [read_bytes(LogFile,from_end=False)]
    if os.path.isfile(CmdFile):
        with open(CmdFile,'r') as f:
            sources.append(f.read().splitlines())
    for lines in sources:
        for line in lines:
            m = MAX_AGE.match(line)
            if m:
                return fortran_float(m.group(1))
    return None


#################################################
####  MAIN
#################################################

if not os.path.isfile(LogFile):
    print (ModelName+' -> ERROR: log file not found')
    sys.exit()

last_lines = [l for l in read_bytes(LogFile,from_end=True) if l.strip()][-NLAST:]

if any(EARLY_STOP.search(l) for l in last_lines):
    print (ModelName+' -> The sequence ended normally ! (end of the MS)')
    sys.exit()

final_age = None
for l in last_lines:
    m = NORMAL_END.match(l)
    if m:
        final_age = fortran_float(m.group(1))

if final_age is None:
    print (ModelName+' -> ERROR: '+' | '.join(l.strip() for l in last_lines[-3:]))
    sys.exit()

max_age = get_max_age()
if max_age is None:
    print (ModelName+' -> The sequence ended normally ! (WARNING: MaxAge not found, age not checked)')
elif abs(final_age-max_age)/max_age < AgeTolerance:
    print (ModelName+' -> The sequence ended normally ! (age = {:.5e}, MaxAge = {:.5e})'.format(final_age,max_age))
else:
    print (ModelName+' -> ERROR: final age {:.5e} differs from MaxAge {:.5e} (relative tolerance {:g}). Last lines: '.format(final_age,max_age,AgeTolerance)
           +' | '.join(l.strip() for l in last_lines[-3:]))
