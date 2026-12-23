#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
@author: Jérôme Bétrisey
This file is part of ATHENA (GNU GPL v3 or later, see LICENSE).

Explanation: Classes used by utilities.py:
               - AIMS_MCMC    : reads a best model file of AIMS (best_MCMC_model.txt,
                                best_grid_model.txt, statistical_model.txt)
               - AIMS_results : reads the values and uncertainties of results_big.txt
               - FreqFile     : reads a frequency file (observations or LOSC .freq file),
                                checks the mode identification and computes the large
                                separation
               - FreqCompare  : compares observed and modelled frequencies (echelle
                                diagram, chi2, surface effects, files for InversionKit)
             and the function BG2_correction (surface effects of Ball & Gizon 2014).

"""

#################################################
####  IMPORTS
#################################################

import sys
import numpy as np
import pandas as pd

import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import matplotlib.lines as mlines


#################################################
####  FUNCTIONS
#################################################

def BG2_correction(f,I,fc,Am1,A3):
    '''
    Surface effects of Ball & Gizon (2014), two-term formula.
    Input:
        f      : frequencies, one array per l
        I      : normalised inertias, one array per l
        fc     : characteristic frequency (same unit as f)
        Am1,A3 : coefficients of the correction (AIMS convention)
    Output:
        corrected frequencies, one array per l
    '''
    fcorr = []
    for i in range(np.shape(f)[0]):
        fadim = f[i]/fc
        df = (Am1*fadim**(-1) + A3*fadim**3) / I[i]
        fcorr.append((fadim + df)*fc)
    return np.array(fcorr,dtype=object)


#################################################
####  CLASSES
#################################################

class AIMS_MCMC:
    '''
    Values of the parameters of a best model file of AIMS (self.parameters, pandas
    DataFrame indexed by the parameter names). The reading stops at the frequencies.
    '''
    def __init__(self,FilePath):
        self.path       = FilePath
        self.parameters = None
        self.__get_data(FilePath)

    def __get_data(self,FilePath):
        # read data
        ParamName  = []
        ParamValue = []
        with open(FilePath,'r') as f:
            for line in f:
                if line[0] == '#' or line.split() == []:
                    continue
                if 'l    n' in line:
                    break
                tmp = line.split()
                ParamName.append(tmp[0])
                ParamValue.append(float(tmp[-1]))

        # deal with duplicates
        flag_Mass = False
        flag_Age  = False
        for i,pn in enumerate(ParamName):
            if 'Mass' in pn:
                if flag_Mass == False:
                    flag_Mass=True
                else:
                    ParamName[i]=pn+'2'
            if 'Age' in pn:
                if flag_Age == False:
                    flag_Age=True
                else:
                    ParamName[i]=pn+'2'

        # store data
        self.parameters = pd.DataFrame(data=ParamValue,index=ParamName)


#############################################################################
#############################################################################

class AIMS_results:
    '''
    Values (column 0) and uncertainties (column 1) of the parameters in results_big.txt
    (self.parameters, pandas DataFrame indexed by the parameter names). The reading
    stops at the correlation matrix.
    '''
    def __init__(self,FilePath):
        self.parameters = None
        self.__get_data(FilePath)

    def __get_data(self,FilePath):
        ParamName  = []
        ParamValue = []
        ParamError = []
        with open(FilePath,'r') as f:
            for line in f:
                if line[0] == '#' or line[0] == '=' or line.split() == []:
                    continue
                if 'Summary' in line:
                    continue
                if 'Correlation matrix' in line:
                    break
                pn,pv,pe = line.split()
                ParamName.append(pn)
                ParamValue.append(float(pv))
                ParamError.append(float(pe))

        flag_Mass = False
        flag_Age  = False
        for i,pn in enumerate(ParamName):
            if 'Mass' in pn:
                if flag_Mass == False:
                    flag_Mass=True
                else:
                    ParamName[i]=pn+'2'
            if 'Age' in pn:
                if flag_Age == False:
                    flag_Age=True
                else:
                    ParamName[i]=pn+'2'

        self.parameters = pd.DataFrame(data=np.array([ParamValue,ParamError]).T,index=ParamName)


#############################################################################
#############################################################################

class FreqFile:
    '''
    Frequency file sorted by l: self.x = [l, n, freq, err (obs) or adim. freq (LOSC), inertia].
    '''
    def __init__(self,FilePath,Observed=False,MinFreq=0,MaxFreq=1e6,Quiet_mode=False):
        self.quiet = Quiet_mode
        self.x = None                # data of the frequency file
        self.InertiaFlag = True      # The default freq file from LOSC has 5 columns whose 5th is inertia
        self.MixedCharacter = False  # keeps track if there are mixed modes
        self.FreqName    = ''        # name of the file without extension
        self.obs         = Observed  # to know if the data is an observational file
        self.cn = None               # number of columns
        self.__get_data(FilePath)    # read the data from the freqfile and update self.x & self.FreqName

        self.l_problematic = []      # list that contains the problematic l
        self.RunCheck()              # check that the data make sense

        self.fmin = MinFreq          # minimal frequency for the computation of the large separation
        self.fmax = MaxFreq          # maximal frequency for the computation of the large separation
        self.Dnu  = None             # large separation
        self.eDnu = None             # uncertainty of the large separation
        self.ReeseMean(MinFreq,MaxFreq)  # update large separation, uses only l=0


    def __get_FreqName(self,FilePath):
        FreqNameExt   = FilePath.split('/')[-1]
        Ext           = FreqNameExt.split('.')[-1]
        if FreqNameExt == Ext:
            self.FreqName = FreqNameExt
        else:
            self.FreqName = FreqNameExt[:-(len(Ext)+1)]
        if self.quiet == False:
            print ('='*len(self.FreqName))
            print (self.FreqName)
            print ('='*len(self.FreqName))


    def __get_data(self,FilePath):
        # get self.FreqName
        self.__get_FreqName(FilePath)

        with open(FilePath, 'r') as f:
            header        = f.readline()
            if 'l' not in header:
                print ('I assume that you do not have a header')
                noheader_flag=True
            else:
                noheader_flag=False
            FirstDataLine = f.readline()
            ColumnNumber  = len(FirstDataLine.split())
            self.cn       = ColumnNumber
        skip = 0 if noheader_flag else 1
        print ("obs =",self.obs,"; ncol =",ColumnNumber,"; header =",not noheader_flag)

        # the loaded data is an observation
        if self.obs:
            # normal case: l, n, freq, error
            if ColumnNumber == 4:
                l,n,freq,efreq = np.loadtxt(FilePath,skiprows=skip,unpack=True)
                inertia = None
                self.InertiaFlag = False
            # inertia in the fourth column and frequency error in the fifth column
            elif ColumnNumber == 5:
                if ("l n  angular frequency(mu Hz)   adimensional frequency  inertia") in header:
                    print ("Warning: LOSC file detected as obs file")
                    l,n,freq,efreq,inertia = np.loadtxt(FilePath,skiprows=skip,unpack=True)
                    efreq*=0 # this is the adimensional frequency, the file does not contain the errors
                else:
                    l,n,freq,inertia,efreq = np.loadtxt(FilePath,skiprows=skip,unpack=True)
            else:
                print('*** WARNING: Unrecognized file structure.')
                sys.exit(1)

        # the loaded data comes from LOSC: l, n, freq, adimensional freq, inertia
        else:
            if ColumnNumber == 5:
                l,n,freq,efreq,inertia = np.loadtxt(FilePath,skiprows=skip,unpack=True)
            # you don't have the inertia
            elif ColumnNumber == 4:
                print ('WARNING: I assume that your file does not contain the inertia.')
                print ()
                l,n,freq,efreq = np.loadtxt(FilePath,skiprows=skip,unpack=True)
                inertia = None
                self.InertiaFlag = False
            else:
                print('*** WARNING: Unrecognized file structure.')
                sys.exit(1)

        # sort the data by l
        columns = [l,n,freq,efreq] if inertia is None else [l,n,freq,efreq,inertia]
        lmax = int(np.amax(l))
        self.x = []
        for col in columns:
            self.x.append(np.array([col[np.where(l==i)] for i in range(lmax+1)],dtype=object))

        # if inertia available, check if there are mixed modes (inertia increasing with n for l>0)
        if self.InertiaFlag:
            for i in range(1,np.shape(self.x[4])[0]):
                if np.any(np.diff(self.x[4][i].astype(float)) >= 0):
                    self.MixedCharacter = True
                    break
            if self.MixedCharacter:
                print ('Mixed modes detected.')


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
            # test if 0 is missing, what is not a problem
            # NB: if 0 is present, it is the fundamental mode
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


    def RunCheck(self):
        # unable to read file
        if self.x is None:
            print (self.FreqName+' [unreadable]')
            return

        LL = np.shape(self.x[0])[0]
        # check mode identification
        for l in range(LL):
            self.__monotone_increasing(self.x[1][l],l)

        # record the problems
        if len(self.l_problematic) != 0:
            print ('WRONG IDENTIFICATION: '+str(self.l_problematic))
        else:
            print ('Correct mode identification.')


    def __get_Reese_mean(self,n,freq,err,list_l):
        '''
        Large separation (weighted linear fit of the frequencies as a function of n,
        same formula as in AIMS). Modes with negative n or outside [fmin,fmax] are
        excluded.
        Input:
            n, freq, err: arrays sorted by l
            list_l: list of the l to use
        '''
        N = len(list_l)
        sum_n_l    = np.zeros(N)
        sum_freq_l = np.zeros(N)
        sum_1_l    = np.zeros(N)
        sort_n    = []
        sort_freq = []
        sort_err  = []

        # loop over l
        for i,l in enumerate(list_l):
            # unwanted values: negative n and extreme frequencies
            neg_n_pos     = np.where(n[l] < 0)[0]
            high_freq_pos = np.where(freq[l] > self.fmax)[0]
            low_freq_pos  = np.where(freq[l] < self.fmin)[0]
            unwanted_pos  = np.unique(np.hstack((neg_n_pos,low_freq_pos,high_freq_pos)))
            neg_flag      = neg_n_pos.size > 0

            # select relevant n and frequencies for the computation of the large separation
            sn    = np.delete(n[l],unwanted_pos)
            sfreq = np.delete(freq[l],unwanted_pos)
            serr  = np.delete(err[l],unwanted_pos)
            sort_n.append(sn)
            sort_freq.append(sfreq)
            sort_err.append(serr)

            print ('l = {0:>2.0f} ; Nl = {1:>3.0f} ; negative n = {2}'.format(l,len(sn),neg_flag))
            if len(sn) == 0:
                print ('WARNING: no mode for l={:.0f} taken into account !'.format(l))
                continue

            sum_n_l[i]    = np.sum(sn/(serr**2))    # <n>_l = sum_li(n_{l_i}/e_{l_i}**2)
            sum_freq_l[i] = np.sum(sfreq/(serr**2)) # <f>_l = sum_li(f_{l_i}/e_{l_i}**2)
            sum_1_l[i]    = np.sum(1./(serr)**2)    # <1>_l = sum_i(1/e_{l_i}**2)

        sort_n    = np.hstack(sort_n)
        sort_freq = np.hstack(sort_freq)
        sort_err  = np.hstack(sort_err)

        sum_nf = np.sum(sort_n*sort_freq/(sort_err**2)) # <nf>  = sum_i(n_i*f_i/e_i**2)
        sum_n2 = np.sum(sort_n**2/(sort_err**2))        # <n^2> = sum_i(n_i**2/e_i**2)

        ok = sum_1_l > 0
        large_separation     = (sum_nf - np.sum(sum_freq_l[ok]*sum_n_l[ok]/sum_1_l[ok])) / (sum_n2 - np.sum(sum_n_l[ok]**2/sum_1_l[ok]))
        sig_large_separation = np.sqrt(1./(sum_n2 - np.sum(sum_n_l[ok]**2/sum_1_l[ok])))
        print ('Large separation: ',large_separation)
        print ()

        self.Dnu  = large_separation
        self.eDnu = sig_large_separation


    def ReeseMean(self,MinFreq=0,MaxFreq=1e6,l=0,full=False):
        # update the attributes
        self.fmin = MinFreq
        self.fmax = MaxFreq

        # harmonic degrees used
        if full == True:
            l = list(range(np.shape(self.x[0])[0]))
        elif np.ndim(l) == 0:
            l = [l]
        if any(int(li) != li for li in l):
            raise ValueError('l must contain integers')
        l = [int(li) for li in l]

        # weights: observational errors, uniform weights otherwise
        err = self.x[3]
        if not self.obs or all(np.all(e == 0) for e in err):
            err = np.array([np.ones_like(e,dtype=float) for e in self.x[2]],dtype=object)

        # compute large separation
        self.__get_Reese_mean(self.x[1],self.x[2],err,l)


#############################################################################
#############################################################################

class FreqCompare:
    '''
    Comparison of observed (self.O) and modelled (self.M) frequencies.
    '''
    def __init__(self,FilePathObs,FilePathMod1,O=None,M=None,Quiet_mode=False):
        self.quiet = Quiet_mode
        if O is None:
            self.O = FreqFile(FilePathObs,Observed=True,Quiet_mode=Quiet_mode)   # observed frequencies
        else:
            self.O = O
        if M is None:
            self.M = FreqFile(FilePathMod1,MinFreq=self.O.x[2][0][0],MaxFreq=self.O.x[2][0][-1],Quiet_mode=Quiet_mode)  # modelled frequencies
        else:
            self.M = M
        self.FreqCorrSurf = None     # modelled frequencies corrected for the surface effects
        self.Dnu          = None     # large separation


    def __SelectFreq(self,l,SurfEffects=False,fc=None):
        '''
        Observed and modelled modes of degree l with the same n.
        '''
        nObs = self.O.x[1][l]
        fObs = self.O.x[2][l]
        if len(self.O.x) == 5: # the observed model was generated by osc
            eObs = None
        else: # the observed model is a real observation
            eObs = self.O.x[3][l]

        nMod = self.M.x[1][l]
        fMod = self.M.x[2][l]
        if fc is not None:
            IMod = self.M.x[4][l]
            dAm1 = fc/IMod * (fMod/fc)**-1
            dA3  = fc/IMod * (fMod/fc)**3
        if SurfEffects:
            fSurf = self.FreqCorrSurf[l]
        else:
            fSurf = None

        CommonElements, nObs_pos, nMod_pos = np.intersect1d(nObs,nMod,return_indices=True)

        if eObs is not None:
            eObs = eObs[nObs_pos]
        if fSurf is not None:
            fSurf = fSurf[nMod_pos]

        if fc is not None:
            return fMod[nMod_pos],fSurf,nObs[nObs_pos],fObs[nObs_pos],eObs,dAm1[nMod_pos],dA3[nMod_pos]
        else:
            return fMod[nMod_pos],fSurf,nObs[nObs_pos],fObs[nObs_pos],eObs


    def __warn_unmatched(self,n_matched):
        n_obs = len(np.hstack(self.O.x[1]))
        if n_matched < n_obs:
            print ('WARNING: {}: only {:d}/{:d} observed modes have a modelled mode with the same (l,n)'.format(self.M.FreqName,n_matched,n_obs))


    def __guess_f0(self):
        '''
        Reference frequency of the echelle diagram: the boundary of the diagram is put
        in the middle of the largest gap between the reduced observed frequencies, so
        that the ridges are not cut.
        '''
        f      = np.hstack(self.O.x[2]).astype(float)
        phases = np.sort(np.mod(f,self.Dnu))

        # find the largest gap, including the periodic boundary
        gaps = np.diff(np.r_[phases,phases[0]+self.Dnu])
        i    = np.argmax(gaps)

        # center the boundary in the largest gap
        return (phases[i] + gaps[i]/2) % self.Dnu


    def echelle_diagram(self,f0=None,SurfEffects=False,method=None,return_chi2=False,make_plot=True,save=False,SaveName=None):
        '''
        Echelle diagram of the observed and modelled frequencies (large separation of
        the observed l=0 modes) and chi2 of the frequency differences. If f0 is None,
        the reference frequency is chosen so that the ridges are not cut. If save, the
        figure is saved as SaveName (default: <model>-echelle_diagram.png).
        '''
        # get lmax+1
        LL = min(np.shape(self.O.x[1])[0],np.shape(self.M.x[1])[0])

        if self.quiet == False:
            print ('===============')
            print ('Echelle diagram')
            print ('===============')
            print ('Large separation (only l0)')
            print ('--------------------------')
        self.O.ReeseMean(full=False)
        self.Dnu = self.O.Dnu
        if self.quiet == False:
            print ('WARNING: The large separation based on only l=0 is used for further computations.')
            print ()
        if f0 is None:
            f0 = self.__guess_f0()

        markers  = ['s','o','d','v','p','h']

        # initialise chi2
        chi2      = 0
        n_matched = 0

        # create figure
        if make_plot:
            plt.figure(figsize=(8,6),dpi=300)

        # plot points on the figure
        for l in range(LL):
            fM_l,fS_l,nO_l,fO_l,eO_l = self.__SelectFreq(l,SurfEffects=SurfEffects)
            n_matched += len(fO_l)

            kObs = (fO_l-f0)//self.Dnu
            kMod = (fM_l-f0)//self.Dnu

            ordinateObs = f0+kObs*self.Dnu
            abscissaObs = fO_l - ordinateObs
            ordinateMod = f0+kMod*self.Dnu
            abscissaMod = fM_l - ordinateMod

            # update chi2
            if eO_l is not None:
                chi2 += np.sum((fO_l-fM_l)**2/eO_l**2)
            else:
                chi2 += np.sum((fO_l-fM_l)**2)

            if make_plot:
                # plot observed frequencies
                plt.errorbar(abscissaObs,fO_l,xerr=eO_l,marker=markers[l],linestyle = 'None',color='orange')
                # plot modelled frequencies
                plt.errorbar(abscissaMod,fM_l,marker=markers[l],linestyle = 'None',color='blueviolet')
                # plot modelled frequencies corrected for surface effects
                if SurfEffects:
                    kSurf = (fS_l-f0)//self.Dnu
                    ordinateSurf = f0+kSurf*self.Dnu
                    abscissaSurf = fS_l - ordinateSurf
                    plt.errorbar(abscissaSurf,fS_l,marker=markers[l],linestyle = 'None',color='cyan')
        self.__warn_unmatched(n_matched)

        if make_plot:
            # choose delimitations of the figure
            plt.axvline(self.Dnu,linestyle='--',color='k',label='$\\Delta\\nu$={:.2f}'.format(self.Dnu))
            plt.xlim(0,self.Dnu*1.1)

            # label the title and the axes
            plt.title(self.M.FreqName.split('/')[-1])
            plt.xlabel('Reduced frequency (f0 = {:.2f} $\\mu$Hz) [$\\mu$Hz]'.format(f0),size=16)
            plt.ylabel('Frequency [$\\mu$Hz]',size=16)
            plt.tick_params(labelsize=13)

            # create the legend
                # observed frequencies
            handles = [mpatches.Patch(color='orange')]
            labels  = [r'$\nu_{\mathrm{obs}}$']
                # modelled frequencies
            handles.append(mpatches.Patch(color='blueviolet'))
            labels.append(r'$\nu_{\mathrm{theo}}$')
                # modelled frequencies corrected for surface effects
            if SurfEffects:
                handles.append(mpatches.Patch(color='cyan'))
                labels.append(r'$\nu_{\mathrm{theo}}^{\mathrm{surf}}$')
                # large separation
            handles.append(mlines.Line2D([],[], color='k', marker='$---$' ,markersize=16, markeredgewidth=2,linestyle='None'))
            labels.append(r'$\Delta\nu$={:.2f}'.format(self.Dnu))
                # l's
            for l in range(LL):
                handles.append(mlines.Line2D([],[], color='grey', marker=markers[l], linestyle='None'))
                labels.append(r'$l='+"{0:d}".format(l)+r'$')
            plt.legend(handles, labels, loc='upper right', bbox_to_anchor=(1.2,1), ncol=1, prop={'size':13})
            plt.tight_layout()

            # save the figure
            if save:
                if SaveName is None:
                    SaveName = self.M.FreqName+'-echelle_diagram.png'
                plt.savefig(SaveName,dpi=300)
                if self.quiet == False:
                    print ('-> echelle diagram saved: '+SaveName)
            plt.close('all')

        # return chi2
        if return_chi2:
            chi2 /= len(np.hstack(self.O.x[1]))
            return chi2


    def apply_BG2(self,val_BG2):
        '''
        Correct the modelled frequencies for the surface effects (BG2), with
        val_BG2 = [fc,Am1,A3], and plot the echelle diagram.
        '''
        fc,Am1,A3 = val_BG2
        self.FreqCorrSurf = BG2_correction(self.M.x[2],self.M.x[4],fc,Am1,A3)

        # create the echelle diagram
        self.echelle_diagram(save=True,SurfEffects=True,method='BG2',
                             SaveName=self.M.FreqName+'-BG2_echelle_diagram.png')


    def DiffInvKit(self,SurfEffects=False,method=None,val_BG2=[]):
        '''
        Write the file for InversionKit with the relative frequency differences
        (n, l, (fobs-fmod)/fmod, error). If SurfEffects, the modelled frequencies are
        corrected for the surface effects (apply_BG2 must be called before) and, if
        val_BG2 = [fc,sig_Am1,sig_A3] is given, the uncertainties of the BG2
        coefficients are propagated.
        '''
        if SurfEffects and method is None:
            print ('*** WARNING: the method for the surface correction is missing.')
            return

        # get lmax+1
        LL = min(np.shape(self.O.x[1])[0],np.shape(self.M.x[1])[0])

        # compute the frequency difference and the associated uncertainty
        nO  = []
        lO  = []
        DF  = []
        eDF = []
        for l in range(LL):
            if val_BG2 != []:
                fM_l,fS_l,nO_l,fO_l,eO_l,dAm1_l,dA3_l = self.__SelectFreq(l,SurfEffects=SurfEffects,fc=val_BG2[0])
            else:
                fM_l,fS_l,nO_l,fO_l,eO_l = self.__SelectFreq(l,SurfEffects=SurfEffects)
            nO.append(nO_l)
            lO.append(np.ones_like(nO_l)*l)
            if SurfEffects:
                DF.append((fO_l-fS_l)/fS_l) # delta_x/x = (x_obs-x_ref)/x_ref
                if val_BG2 != []:
                    tmp = (eO_l/fS_l)**2 + (val_BG2[1]*fO_l/fS_l**2*dAm1_l)**2 + (val_BG2[2]*fO_l/fS_l**2*dA3_l)**2
                    eDF.append(np.sqrt(tmp.astype(float)))
                else:
                    eDF.append(eO_l/fS_l)
            else:
                DF.append((fO_l-fM_l)/fM_l) # delta_x/x = (x_obs-x_ref)/x_ref
                eDF.append(eO_l/fM_l)

        # compact data
        nO  = np.hstack(nO)
        lO  = np.hstack(lO)
        DF  = np.hstack(DF)
        eDF = np.hstack(eDF)
        self.__warn_unmatched(len(nO))
        SaveData  = np.array([nO,lO,DF,eDF]).T

        # write file for InversionKit
        if SurfEffects:
            SaveName = self.M.FreqName+'-SurfDiffFreq-'+method+'.txt'
        else:
            SaveName = self.M.FreqName+'-DiffFreq.txt'
        np.savetxt(SaveName,SaveData,fmt='%4.0f %3.0f %24.16e %23.16e')

        print ()
        print ('-> TextFile for InversionKit created')
