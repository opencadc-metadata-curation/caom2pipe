# ***********************************************************************
# ******************  CANADIAN ASTRONOMY DATA CENTRE  *******************
# *************  CENTRE CANADIEN DE DONNÉES ASTRONOMIQUES  **************
#
#  (c) 2026.                            (c) 2026.
#  Government of Canada                 Gouvernement du Canada
#  National Research Council            Conseil national de recherches
#  Ottawa, Canada, K1A 0R6              Ottawa, Canada, K1A 0R6
#  All rights reserved                  Tous droits réservés
#
#  NRC disclaims any warranties,        Le CNRC dénie toute garantie
#  expressed, implied, or               énoncée, implicite ou légale,
#  statutory, of any kind with          de quelque nature que ce
#  respect to the software,             soit, concernant le logiciel,
#  including without limitation         y compris sans restriction
#  any warranty of merchantability      toute garantie de valeur
#  or fitness for a particular          marchande ou de pertinence
#  purpose. NRC shall not be            pour un usage particulier.
#  liable in any event for any          Le CNRC ne pourra en aucun cas
#  damages, whether direct or           être tenu responsable de tout
#  indirect, special or general,        dommage, direct ou indirect,
#  consequential or incidental,         particulier ou général,
#  arising from the use of the          accessoire ou fortuit, résultant
#  software.  Neither the name          de l'utilisation du logiciel. Ni
#  of the National Research             le nom du Conseil National de
#  Council of Canada nor the            Recherches du Canada ni les noms
#  names of its contributors may        de ses  participants ne peuvent
#  be used to endorse or promote        être utilisés pour approuver ou
#  products derived from this           promouvoir les produits dérivés
#  software without specific prior      de ce logiciel sans autorisation
#  written permission.                  préalable et particulière
#                                       par écrit.
#
#  This file is part of the             Ce fichier fait partie du projet
#  OpenCADC project.                    OpenCADC.
#
#  OpenCADC is free software:           OpenCADC est un logiciel libre ;
#  you can redistribute it and/or       vous pouvez le redistribuer ou le
#  modify it under the terms of         modifier suivant les termes de
#  the GNU Affero General Public        la “GNU Affero General Public
#  License as published by the          License” telle que publiée
#  Free Software Foundation,            par la Free Software Foundation
#  either version 3 of the              : soit la version 3 de cette
#  License, or (at your option)         licence, soit (à votre gré)
#  any later version.                   toute version ultérieure.
#
#  OpenCADC is distributed in the       OpenCADC est distribué
#  hope that it will be useful,         dans l’espoir qu’il vous
#  but WITHOUT ANY WARRANTY;            sera utile, mais SANS AUCUNE
#  without even the implied             GARANTIE : sans même la garantie
#  warranty of MERCHANTABILITY          implicite de COMMERCIALISABILITÉ
#  or FITNESS FOR A PARTICULAR          ni d’ADÉQUATION À UN OBJECTIF
#  PURPOSE.  See the GNU Affero         PARTICULIER. Consultez la Licence
#  General Public License for           Générale Publique GNU Affero
#  more details.                        pour plus de détails.
#
#  You should have received             Vous devriez avoir reçu une
#  a copy of the GNU Affero             copie de la Licence Générale
#  General Public License along         Publique GNU Affero avec
#  with OpenCADC.  If not, see          OpenCADC ; si ce n’est
#  <http://www.gnu.org/licenses/>.      pas le cas, consultez :
#                                       <http://www.gnu.org/licenses/>.
#
#  $Revision: 4 $
#
# ***********************************************************************
#

import os
import shutil
import subprocess

import pytest
from caom2 import Algorithm, SimpleObservation

from caom2pipe import manage_composable as mc
from caom2pipe import plane_metadata_compute_augmentation as pm


def _observation():
    return SimpleObservation(
        collection='TEST',
        observation_id='obs1',
        algorithm=Algorithm('exposure'),
    )


def _config(tmp_path, log_to_file=False):
    config = mc.Config()
    config.working_directory = str(tmp_path)
    config.log_to_file = log_to_file
    config.log_file_directory = str(tmp_path / 'logs')
    config.lookup = {pm.VALIDATOR_LOOKUP: '/usr/bin/caom2-validator'}
    return config


def _names(directory, observation_id='obs1'):
    return (
        os.path.join(directory, f'{observation_id}.compute.in.xml'),
        os.path.join(directory, f'{observation_id}.compute.out.xml'),
    )


def test_missing_lookup_raises(tmp_path):
    config = _config(tmp_path)
    config.lookup = {}
    with pytest.raises(mc.CadcException, match=pm.VALIDATOR_LOOKUP):
        pm.visit(_observation(), config=config, working_directory=str(tmp_path))
    assert os.listdir(tmp_path) == []


def test_failure_phrase_raises_and_deletes_files(tmp_path, monkeypatch):
    def fake_run(command, capture_output, text):
        assert command[1:] == ['--compute', command[2], command[3]]
        return subprocess.CompletedProcess(
            command,
            0,
            stdout='failed to compute metadata for plane TEST/obs1/plane1\n',
            stderr='',
        )

    monkeypatch.setattr(pm.subprocess, 'run', fake_run)
    config = _config(tmp_path, log_to_file=False)
    with pytest.raises(mc.CadcException, match='failed to compute metadata for plane'):
        pm.visit(_observation(), config=config, working_directory=str(tmp_path))
    in_fqn, out_fqn = _names(str(tmp_path))
    assert not os.path.exists(in_fqn)
    assert not os.path.exists(out_fqn)


def test_nonzero_exit_raises(tmp_path, monkeypatch):
    def fake_run(command, capture_output, text):
        return subprocess.CompletedProcess(command, 1, stdout='', stderr='boom')

    monkeypatch.setattr(pm.subprocess, 'run', fake_run)
    config = _config(tmp_path)
    with pytest.raises(mc.CadcException, match='returncode 1'):
        pm.visit(_observation(), config=config, working_directory=str(tmp_path))


def test_success_returns_output_and_keeps_files_when_logging(tmp_path, monkeypatch):
    def fake_run(command, capture_output, text):
        shutil.copy(command[2], command[3])
        return subprocess.CompletedProcess(command, 0, stdout='', stderr='')

    monkeypatch.setattr(pm.subprocess, 'run', fake_run)
    config = _config(tmp_path, log_to_file=True)
    result = pm.visit(_observation(), config=config, working_directory=str(tmp_path))
    assert result.observation_id == 'obs1'
    in_fqn, out_fqn = _names(config.log_file_directory)
    assert os.path.exists(in_fqn)
    assert os.path.exists(out_fqn)
    assert not os.path.exists(os.path.join(str(tmp_path), 'obs1.compute.in.xml'))
