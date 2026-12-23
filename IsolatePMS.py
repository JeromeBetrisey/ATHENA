#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
@author: Jérôme Bétrisey
This file is part of ATHENA (GNU GPL v3 or later, see LICENSE).

Usage: python3 IsolatePMS.py ModelName [Xc_threshold]
       (run in the folder of the CLES sequence)

Explanation: This code isolates the pre-main sequence (PMS) models of a CLES sequence
             (version 19.2, Scuflaire et al. 2008) in the folder PMS_models. A model
             with |Xc - Xc(first model)| < Xc_threshold (default 0.01) is considered
             as a PMS model. The input file is the summary file generated with the
             command "summary" of CLES.

"""

#################################################
####  IMPORTS
#################################################

import os
import sys
import shutil
import numpy as np


#################################################
####  DATA
#################################################

PythonScriptName = sys.argv[0]
ModelName        = sys.argv[1]
Xc_threshold     = float(sys.argv[2]) if len(sys.argv) > 2 else 0.01
SummaryPath      = ModelName+'-sum.txt'
host_dir         = 'PMS_models'


#################################################
####  MAIN
#################################################

# get the model numbers and Xc from summary file
try:
    num,Xc = np.loadtxt(SummaryPath,usecols=(0,4),unpack=True,ndmin=2)
except Exception as e:
    sys.exit('*** Error (IsolatePMS.py): unable to read '+SummaryPath+' ('+str(e)+') ***')

# create host directory for the files of the pre-main sequence
os.makedirs(host_dir,exist_ok=True)

# move the PMS models
cnt     = 0
missing = 0
for n,xc in zip(num,Xc):
    if abs(xc-Xc[0]) < Xc_threshold:
        fullname = ModelName+'-'+str(int(n)).zfill(4)+'.dat'
        if not os.path.isfile(fullname):
            missing += 1
            continue
        shutil.move(fullname,os.path.join(host_dir,fullname))
        print (fullname+' -> ./'+host_dir+'/')
        cnt += 1
print ('-> {:d} PMS models moved into ./{}/'.format(cnt,host_dir))
if missing > 0:
    print ('WARNING: {:d} PMS models not found (already moved or removed?)'.format(missing))
