#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
@author: Jérôme Bétrisey
This file is part of ATHENA (GNU GPL v3 or later, see LICENSE).

Usage: python3 CheckModeID.py FreqFile lmax

Explanation: This code checks the mode identification of a .freq file from LOSC (version 42.2,
             Scuflaire et al. 2008). For each l, the radial orders n must increase by 1 (the
             missing n=0 between n=-1 and n=1 is allowed). The file must contain all the l
             from 0 to lmax, each with at least one mode.

"""

#################################################
####  IMPORTS
#################################################

import numpy as np
import sys


#################################################
####  DATA
#################################################

PythonScriptName = sys.argv[0]
if len(sys.argv) != 3:
    sys.exit('*** Error: invalid command line -> python3 CheckModeID.py FreqFile lmax ***')
FileName         = sys.argv[1]
lmax_expected    = int(sys.argv[2])


#################################################
####  CLASSES
#################################################
   
class FreqFile:
    '''
    Public:
        Variables:
            x: array that contains the data
            FreqName: string with the name of the file containing the data
            lmax: highest harmonic order l in the data
            l_problematic: list that contains the problematic l
        Functions:
            get_data(FilePath): to update the data (automatically done during class 
                                initialisation) given the data path
            RunCheck(): to check if the n are correctly ordered and output the problems
    Private:
        Functions:
            __get_FreqName(FilePath): get string of the freqfile from data path
            __monotone_increasing(internal variables): routine that performs the check
    '''
    
    
    #################################################
    ####  Class Initialisation
    #################################################
    
    def __init__(self,FilePath):
        self.x = None             # dummy attribute initialisation to store the data from the freqfile (only n for efficiency)
        self.FreqName = None      # dummy attribute initialisation for FreqName
        self.lmax = None          # highest harmonic order l in the data
        self.get_data(FilePath)   # read the data from the freqfile and update self.x & self.FreqName
        self.l_problematic = []   # list that contains the problematic l
        
     
        
    #################################################
    ####  Class Routines
    #################################################       
        
    def __get_FreqName(self,FilePath):
        FreqNameExt   = FilePath.split('/')[-1]
        Ext           = FreqNameExt.split('.')[-1]
        self.FreqName = FreqNameExt[:-(len(Ext)+1)]
        
        
    #################################################
    #################################################
        
    def get_data(self,FilePath):
        try:
            l,n = np.loadtxt(FilePath,skiprows=1,usecols=(0,1),unpack=True)

            self.lmax = int(np.amax(l))
            rn       = []
    
            for i in range(self.lmax+1):
                it_pos = np.where(l==i)
                rn.append(n[it_pos])
        
            self.x = np.array(rn,dtype=object)   
            self.__get_FreqName(FilePath)

        except Exception:
            self.__get_FreqName(FilePath)
      
    
    #################################################
    #################################################
        
    def __monotone_increasing(self,X,l):
        '''
        Input: 
            X: 1D-array with N elements, contains the n's for a given l
            l: l associated with the n's
        Output: 
            tells if the elements are monotonically increasing by 1, if not tells which l 
            are problematic 
        '''  

        DiffArray = np.diff(X)
        Ordered = np.all(DiffArray==1)
        
        if Ordered == False:
            # test if 0 is missing, what is normal and not a problem
            if X[0]<0:
                ProblematicElementsPos = np.where(DiffArray != 1)[0]
                if len(ProblematicElementsPos) == 1:
                    if X[ProblematicElementsPos] == -1 and X[ProblematicElementsPos+1] == 1:
                        pass # i.e. Ordered = True
                    else:
                        self.l_problematic.append(l)
                else:
                    self.l_problematic.append(l)
            else:
                self.l_problematic.append(l)
  
    
    #################################################
    #################################################
    
    def RunCheck(self):
        # unable to read file 
        if self.x is None:
            print (self.FreqName+' [unreadable]')
            return

        # check that you have all l
        if self.lmax != lmax_expected:
            print (self.FreqName+' [lmax = {:.0f} expected, and lmax = {:.0f} in freq file]'.format(lmax_expected,self.lmax))
            return

        # check that each l has at least one mode
        l_empty = [l for l in range(self.lmax+1) if len(self.x[l]) == 0]
        if len(l_empty) != 0:
            print (self.FreqName+' [no mode for l = '+', '.join(str(l) for l in l_empty)+']')
            return

        # check mode identification
        for l in range(self.lmax+1):
            self.__monotone_increasing(self.x[l],l)

        # record the problems and put them in a file (via the bash script)
        if len(self.l_problematic) != 0:
            print (self.FreqName+' '+str(self.l_problematic))
        else:
            print (self.FreqName+' -> The mode identification is consistent !')

 
   
#################################################
####  MAIN
#################################################    
        
F = FreqFile(FileName)
F.RunCheck()
