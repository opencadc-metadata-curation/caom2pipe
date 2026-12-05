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

import logging
import os
import subprocess

from caom2 import Observation
from caom2pipe import manage_composable as mc


LOGGER = logging.getLogger(__name__)
FAILURE_PHRASE = 'failed to compute metadata for plane'
VALIDATOR_LOOKUP = 'caom2_validator_fqn'


def visit(observation, **kwargs):
    """Run caom2-validator --compute and return the observation it writes."""
    mc.check_param(observation, Observation)
    config = kwargs.get('config')
    if config is None or not isinstance(config, mc.Config):
        raise mc.CadcException('Require a config.')
    executable = config.lookup.get(VALIDATOR_LOOKUP)
    if not executable:
        raise mc.CadcException(f'Require config.lookup {VALIDATOR_LOOKUP}.')

    directory = _xml_directory(config, kwargs.get('working_directory'))
    mc.create_dir(directory)
    in_fqn = os.path.join(directory, f'{observation.observation_id}.compute.in.xml')
    out_fqn = os.path.join(directory, f'{observation.observation_id}.compute.out.xml')
    try:
        mc.write_obs_to_file(observation, in_fqn)
        completed = _run_compute(executable, in_fqn, out_fqn)
        captured = f'{completed.stdout or ""}{completed.stderr or ""}'
        if completed.returncode != 0 or FAILURE_PHRASE in captured:
            raise mc.CadcException(
                f'Plane metadata compute failed for {observation.observation_id}. '
                f'returncode {completed.returncode}. output {captured}'
            )
        result = mc.read_obs_from_file(out_fqn)
        LOGGER.info(f'Completed plane metadata compute for {observation.observation_id}.')
        return result
    finally:
        if not config.log_to_file:
            _remove(in_fqn)
            _remove(out_fqn)


def _xml_directory(config, working_directory):
    if config.log_to_file:
        if not config.log_file_directory:
            raise mc.CadcException('Require log_file_directory when log_to_file is True.')
        return config.log_file_directory
    if not working_directory:
        raise mc.CadcException('Require a working_directory.')
    return working_directory


def _run_compute(executable, in_fqn, out_fqn):
    command = [executable, '--compute', in_fqn, out_fqn]
    LOGGER.debug(' '.join(command))
    try:
        return subprocess.run(command, capture_output=True, text=True)
    except OSError as ex:
        raise mc.CadcException(f'Could not execute {executable}. {ex}') from ex


def _remove(fqn):
    if os.path.exists(fqn):
        os.remove(fqn)
