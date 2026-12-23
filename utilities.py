#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
@author: Jérôme Bétrisey
This file is part of ATHENA (GNU GPL v3 or later, see LICENSE).

Explanation: Helper routines called by AIMS_to_CLES.sh and CLES_to_InvKit.sh.
             The first argument selects the routine (all the options come from
             config.sh through the bash scripts):

    python3 utilities.py AIMS_to_CLES ResType SaveName SurfPrescription UseAimsAge CmdTemplate MaxAgeDefault
        -> write the CLES cmd file from the AIMS results (run in the ${target}_AIMS folder)
    python3 utilities.py Match_radius ModelName RadiusTolerance PMS_Xc_threshold
        -> number (4 digits) of the main-sequence model matching the AIMS radius
    python3 utilities.py Match_echelle PathObsFreq ModelName SurfPrescription [nb_min nb_max]
        -> number of the sequence model with the best echelle diagram (chi2), among the
           models nb_min to nb_max if given
    python3 utilities.py Make_DiffInvKit_File PathObsFreq ModelName SurfPrescription
        -> files with the relative frequency differences for InversionKit
    python3 utilities.py LastModelInSeq PathSequence ModelName
        -> number of the last model of the evolutionary sequence

"""

#################################################
####  IMPORTS
#################################################

import os
import sys
import glob as glob
import numpy as np
import classes as AT


#################################################
####  DATA
#################################################

PythonScriptName = sys.argv[0]
BranchType       = sys.argv[1]


#################################################
####  DEFAULT VALUES
#################################################
# names of the AIMS output files
filename_GRID_model   = 'best_grid_model.txt'
filename_MCMC_model   = 'best_MCMC_model.txt'
filename_STAT_model   = 'statistical_model.txt'
filename_AIMS_results = 'results_big.txt'

# names of the parameters in the AIMS output files. Adapt them if your AIMS grid
# uses other names. A list gives alternative names, tried in order.
AIMS_PARAM_NAMES = {
    'mass'      : 'Mass',
    'log_Z'     : 'log_Z',
    'Y'         : 'Y',
    'age'       : 'Age',                          # in Myr
    'radius'    : 'Radius',                       # in solar radius
    'teff'      : 'Teff',
    'log_g'     : 'log_g',
    'overshoot' : ['Overshooting','alpha_Over'],  # optional (0 if absent)
    # surface effects coefficients
    'A3'        : 'A3_surf',
    'Am1'       : 'Am1_surf',
    'alpha'     : 'alpha_surf',
    'beta'      : 'beta_Sonoi2015',
    'A'         : 'A_surf',
    'b'         : 'b_Kjeldsen2008',
}

# keys of the CLES cmd file written by ATHENA (must not be in the cmd template)
CMD_KEYS_FROM_AIMS = ['Mass','X','Z','MaxAge','AlphaOver']

# surface effects prescriptions supported by the echelle matching and the inversions
SUPPORTED_SURF_DOWNSTREAM = ['BG2']


#################################################
####  CONSTANTS
#################################################
Lsun                      = 3.8275e26       # solar luminosity      [W] (IAU 2015, resol. B3)
Stefan_Boltzmann_constant = 5.670374e-8     # Stefan-Boltzmann      [W/m^2/K^4]
G                         = 6.67430e-8      # gravitational constant [cm^3/g/s^2] (CODATA 2018)
Msun                      = 1.9884098707e33 # solar mass            [g] (IAU 2015, resol. B3)
Rsun                      = 6.957e10        # solar radius          [cm] (IAU 2015, resol. B3)


#################################################
####  ROUTINES
#################################################

def error(msg):
    sys.exit('*** Error (utilities.py): '+msg+' ***')


def get_param(model,key,col=0,default=None):
    '''
    Return the value (col=0) or the uncertainty (col=1) of the AIMS parameter
    identified by key in AIMS_PARAM_NAMES.
    '''
    names = AIMS_PARAM_NAMES[key]
    if isinstance(names,str):
        names = [names]
    for name in names:
        if name in model.parameters.index:
            return float(model.parameters.loc[name].iloc[col])
    if default is not None:
        return default
    error('parameter '+' or '.join(names)+' not found in the AIMS file. '
          'Adapt AIMS_PARAM_NAMES in utilities.py to the names of your AIMS grid')


def check_surf_prescription(surf_prescription):
    if surf_prescription not in SUPPORTED_SURF_DOWNSTREAM:
        error('surface prescription '+surf_prescription+' not supported (supported: '
              +', '.join(SUPPORTED_SURF_DOWNSTREAM)+'). Check surf_prescription in config.sh')


def read_cmd_template(path_template):
    '''
    Read the CLES cmd template (key=value lines, # for comments) and return the
    lines to copy in the cmd file.
    '''
    if not os.path.isfile(path_template):
        error('CLES cmd template not found: '+path_template+'. Check CmdTemplate in config.sh')
    lines = []
    with open(path_template,'r') as f:
        for line in f:
            line = line.split('#')[0].strip()
            if line == '':
                continue
            if '=' not in line:
                error('invalid line in '+path_template+': '+line)
            key = line.split('=')[0].strip()
            if key in CMD_KEYS_FROM_AIMS:
                error(key+' is set from the AIMS results and must not be in '+path_template)
            lines.append(line)
    return lines


#################################################
#################################################

def AIMS_to_CLES_cmd():
    # read terminal arguments
    model_type        = sys.argv[2]
    savefile_cmd_cles = sys.argv[3]
    surf_prescription = sys.argv[4]
    use_age_aims      = sys.argv[5]
    path_template     = sys.argv[6]
    max_age_default   = sys.argv[7]

    # check terminal arguments
    if model_type not in ['BEST_GRID','MCMC','STAT','RESULTS_BIG']:
        error('incorrect model_type argument: '+model_type)
    template_lines = read_cmd_template(path_template)

    # get optimised variables from AIMS
    if model_type == 'STAT':
        if os.path.isfile(filename_STAT_model):
            AIMS_model = AT.AIMS_MCMC(filename_STAT_model)
        else:
            AIMS_model = AT.AIMS_results(filename_AIMS_results)
    elif model_type == 'RESULTS_BIG':
        AIMS_model = AT.AIMS_results(filename_AIMS_results)
    elif model_type == 'BEST_GRID':
        AIMS_model = AT.AIMS_MCMC(filename_GRID_model)
    else: # model_type = 'MCMC'
        AIMS_model = AT.AIMS_MCMC(filename_MCMC_model)

    M   = get_param(AIMS_model,'mass')
    Z   = 10**get_param(AIMS_model,'log_Z')
    Y   = get_param(AIMS_model,'Y')
    Age = get_param(AIMS_model,'age')*1e6
    O   = get_param(AIMS_model,'overshoot',default=0.0)

    # get variable uncertainties from AIMS
    Uncert_model = AT.AIMS_results(filename_AIMS_results)

    # convert optimised variables for CLES
    X = 1.0-Y-Z

    # write CLES command file
    with open(savefile_cmd_cles,'w') as f:
        f.write('Mass='+str(M)+'\n')
        f.write('X='+str(X)+'\n')
        f.write('Z='+str(Z)+'\n')
        if use_age_aims == 'false':
            f.write('MaxAge='+max_age_default+'\n')
        else:
            f.write('MaxAge='+str(Age)+'\n')
        f.write('AlphaOver='+str(O)+'d0\n')
        for line in template_lines:
            f.write(line+'\n')

    # save AIMS radius into a textfile
    R = get_param(AIMS_model,'radius')
    savefile_radius = savefile_cmd_cles.split('.cmd')[0]+'_AIMS_radius'
    with open(savefile_radius,'w') as f:
        f.write(str(R))

    if surf_prescription == 'None': return
    # save AIMS data for surface effects into a textfile
    Teff = get_param(AIMS_model,'teff')
    logg = get_param(AIMS_model,'log_g')
    savefile_surf = savefile_cmd_cles.split('.cmd')[0]+'_AIMS_surface_data'
    if surf_prescription == 'BG1':
        coefs = ['A3']
    elif surf_prescription == 'BG2':
        coefs = ['A3','Am1']
    elif surf_prescription == 'S1':
        coefs = ['alpha']
    elif surf_prescription == 'S2':
        coefs = ['alpha','beta']
    elif surf_prescription == 'K1':
        coefs = ['A']
    elif surf_prescription == 'K2':
        coefs = ['A','b']
    else:
        error('incorrect surf_prescription argument: '+surf_prescription)
    values = [get_param(AIMS_model,c) for c in coefs]
    sigmas = [get_param(Uncert_model,c,col=1) for c in coefs]
    with open(savefile_surf,'w') as f:
        f.write('\n'.join(str(v) for v in [M,R,Teff,logg]+values+sigmas))


#################################################
#################################################

def find_matching_radius_in_sequence():
    # read terminal arguments
    ModelName = sys.argv[2]
    tol       = float(sys.argv[3])  # tolerance on the radius [solar radius]
    Xc_thresh = float(sys.argv[4])  # |Xc - Xc(0)| below which a model is in the PMS

    # read AIMS radius
    path_radius = ModelName+'_AIMS_radius'
    if not os.path.isfile(path_radius):
        error('AIMS radius not found: '+os.path.abspath(path_radius))
    TargetRadius = float(np.loadtxt(path_radius))

    # get model numbers, Teff, L and Xc from summary file
    SummaryPath = ModelName+'-sum.txt'
    if not os.path.isfile(SummaryPath):
        error('summary file not found: '+os.path.abspath(SummaryPath))
    num,logTeff,logL,Xc = np.loadtxt(SummaryPath,usecols=(0,2,3,4),unpack=True,ndmin=2)
    if len(num) == 0:
        error('empty summary file: '+os.path.abspath(SummaryPath))

    # radius of the models [solar radius]
    L    = 10**logL*Lsun  # in W
    Teff = 10**logTeff    # in K
    R    = np.sqrt(L/(4*np.pi*Stefan_Boltzmann_constant*Teff**4))/(Rsun*0.01)

    # candidates: models of the main sequence (same PMS criterion as IsolatePMS.py)
    # whose radius matches the AIMS radius within the tolerance
    MS   = np.abs(Xc-Xc[0]) >= Xc_thresh
    cand = np.where(MS & (np.abs(R-TargetRadius) < tol))[0]
    if len(cand) == 0:
        print ('Issue_empty_pos')
        return

    # if the radius matches in several separate parts of the sequence, keep the last one
    # (most evolved), then take the model with the closest radius
    block_start = np.where(np.diff(cand) != 1)[0]
    if len(block_start) > 0:
        cand = cand[block_start[-1]+1:]
    best = cand[np.argmin(np.abs(R[cand]-TargetRadius))]
    print (str(int(num[best])).zfill(4))


#################################################
#################################################

def apply_BG2(M,path_surf_data):
    # get relevant parameters from AIMS
    Mass,R,Teff,logg,A3,Am1,sig_A3,sig_Am1 = np.loadtxt(path_surf_data,unpack=True)
    Mass *= Msun # in cgs
    R    *= Rsun # in cgs

    # compute characteristic frequency
    fc = 5e5*np.sqrt(G*Mass/R**3)/np.pi

    # replace the modelled frequencies by the frequencies corrected for the surface effects
    M.x[2] = AT.BG2_correction(M.x[2],M.x[4],fc,Am1,A3)


#################################################
#################################################

def find_matching_echelle_in_sequence():
    # read terminal arguments
    path_O            = sys.argv[2]
    ModelName         = sys.argv[3]
    surf_prescription = sys.argv[4]
    check_surf_prescription(surf_prescription)

    # get frequency files (optional window of model numbers: nb_min nb_max)
    FreqFiles = sorted(glob.glob(ModelName+'-atm-[0-9][0-9][0-9][0-9].freq'))
    if len(sys.argv) > 6:
        nb_min,nb_max = int(sys.argv[5]),int(sys.argv[6])
        FreqFiles = [f for f in FreqFiles if nb_min <= int(f[-9:-5]) <= nb_max]
        print ('-> models {:d} to {:d}: {:d} frequency files'.format(nb_min,nb_max,len(FreqFiles)))
    if len(FreqFiles) == 0:
        error('no frequency file found in '+os.getcwd())
    O         = AT.FreqFile(path_O,Observed=True)

    # path of surface effects data
    path_surf_data = '../' + ModelName + '_AIMS_surface_data'
    if not os.path.exists(path_surf_data):
        error('surface effects data not found: '+os.path.abspath(path_surf_data)
              +'. Run the make_cmd_file step of AIMS_to_CLES.sh first')

    # compute chi2
    chi2_list = []
    for i,path_M in enumerate(FreqFiles):
        M = AT.FreqFile(path_M)
        apply_BG2(M,path_surf_data)

        C = AT.FreqCompare(path_O,path_M,O,M)
        chi2 = C.echelle_diagram(return_chi2=True,make_plot=False,save=False)
        chi2_list.append(chi2)

    # find optimal chi2
    ind_min = np.argmin(chi2_list)
    optimal_model_number = FreqFiles[np.argmin(chi2_list)].split('/')[-1].split('-')[-1][:4]
    print ('Nb   chi2')
    for j in range(len(chi2_list)):
        if j == ind_min:
            print (FreqFiles[j].split('/')[-1].split('-')[-1][:4],round(chi2_list[j],4),'<<<<<<<<<')
        else:
            print (FreqFiles[j].split('/')[-1].split('-')[-1][:4],round(chi2_list[j],4))
    print ()
    print ('-> number in evolutionary sequence:',optimal_model_number)
    print ()

    # save optimal echelle diagram
    path_M = FreqFiles[np.argmin(chi2_list)]
    M = AT.FreqFile(path_M)
    apply_BG2(M,path_surf_data)
    C = AT.FreqCompare(path_O,path_M,O,M)
    C.echelle_diagram(return_chi2=False,make_plot=True,save=True,
                      SaveName=M.FreqName+'-lowest_chi2_echelle_diagram.png')

    # save optimal model number into a textfile
    savename_optimal_number = '../echelle_optimal_number'
    with open(savename_optimal_number,'w') as f:
        f.write(optimal_model_number)


#################################################
#################################################

def make_DiffInvKit_files():
    # read terminal arguments
    path_O            = sys.argv[2]
    ModelName         = sys.argv[3]
    surf_prescription = sys.argv[4]
    check_surf_prescription(surf_prescription)

    # initialise class for frequencies
    path_M   = ModelName + '.freq'
    C_nosurf = AT.FreqCompare(path_O,path_M)
    C_surf   = AT.FreqCompare(path_O,path_M)

    # get relevant parameters from AIMS
    path_surf_data = ModelName.split('-')[0] + '_AIMS_surface_data'
    if not os.path.exists(path_surf_data):
        error('surface effects data not found: '+os.path.abspath(path_surf_data))
    Mass,R,Teff,logg,A3,Am1,sig_A3,sig_Am1 = np.loadtxt(path_surf_data,unpack=True)
    Mass *= Msun # in cgs
    R    *= Rsun # in cgs

    # compute characteristic frequency
    fc = 5e5*np.sqrt(G*Mass/R**3)/np.pi

    # make DiffInvKit files
    C_nosurf.DiffInvKit(SurfEffects=False,method=None,val_BG2=[])
    C_surf.apply_BG2(val_BG2=[fc,Am1,A3])
    C_surf.DiffInvKit(SurfEffects=True,method=surf_prescription,val_BG2=[fc,sig_Am1,sig_A3])


#################################################
#################################################

def find_last_model_in_sequence():
    # read terminal arguments
    path_seq  = sys.argv[2]
    ModelName = sys.argv[3]
    # models of the sequence only: ModelName-NNNN.dat (the -atm- models are excluded)
    files = sorted(glob.glob(os.path.join(glob.escape(path_seq),ModelName+'-[0-9][0-9][0-9][0-9].dat')))
    if len(files) == 0:
        error('no model '+ModelName+'-NNNN.dat found in '+os.path.abspath(path_seq))
    LastModel = os.path.basename(files[-1])[-8:-4]
    print (LastModel)


#################################################
####  MAIN
#################################################
if BranchType == 'AIMS_to_CLES':
    AIMS_to_CLES_cmd()
elif BranchType == 'Match_radius':
    find_matching_radius_in_sequence()
elif BranchType == 'Match_echelle':
    find_matching_echelle_in_sequence()
elif BranchType == 'Make_DiffInvKit_File':
    make_DiffInvKit_files()
elif BranchType == 'LastModelInSeq':
    find_last_model_in_sequence()
else:
    error('unknown routine: '+BranchType)
