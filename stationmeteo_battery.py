#!/usr/bin/python
# -*- coding: utf-8 -*-

import lnetatmo
import requests
import json
import sys
import time
from datetime import datetime

# Mail
import smtplib
import os

def sendMail( subject, content ):
    """ Send a simple, stupid, text, UTF-8 mail in Python """

    for ill in [ "\n", "\r" ]:
        subject = subject.replace(ill, ' ')

    headers = {
        'Content-Type': 'text/html; charset=utf-8',
        'Content-Disposition': 'inline',
        'Content-Transfer-Encoding': '8bit',
        'From': '', # To fill
        'To': '', # To fill
        'Date': datetime.now().strftime('%a, %d %b %Y  %H:%M:%S %Z'),
        'X-Mailer': 'python',
        'Subject': subject
    }

    # create the message
    msg = ''
    for key, value in headers.items():
        msg += "%s: %s\n" % (key, value)

    # add contents
    msg += "\n%s\n"  % (content)

    s = smtplib.SMTP("localhost")

    s.sendmail(headers['From'], headers['To'], msg.encode("utf8"))
    s.quit()

authorization = lnetatmo.ClientAuth()
weather = lnetatmo.WeatherStationData(authorization)

user = weather.user
station_id="# To fill" # To fill

for station in weather.rawData :
    if station['_id'] == station_id :
        if not station['reachable']:
            sendMail( "[Netatmo] Station " + station['home_name'] + " injoignable !", "Injoignable depuis " + datetime.utcfromtimestamp( station['last_status_store'] ).strftime('%d-%m-%Y %H:%M:%S') + " UTC." )
        for module in station['modules'] :
            if not module['reachable'] :
                sendMail( "[Netatmo] Module " + module['module_name'] + " injoignable !", "Injoignable depuis " + datetime.utcfromtimestamp( module['last_message'] ).strftime('%d-%m-%Y %H:%M:%S') + " UTC. Sa batterie etait a " + str( module['battery_percent'] ) + " %." )
            elif module['battery_percent'] < 10 :
                sendMail( "[Netatmo] Remplacer les piles du module " + module['module_name'], "Sa batterie est a " + str( module['battery_percent'] ) + " % !" )

# Têtes thermostatiques (NRV) : noms via HomesData, état via HomeStatus
# (nécessite le scope read_thermostat sur le refresh token)
LOW_BATTERY_STATES = ( "low", "very_low" )
ERROR_KEYWORDS = ( "error", "fail", "fault", "calibrat" )

def valveErrors( module, room ):
    """ Anomalies d'une tete : piece injoignable, ou tout champ d'erreur renseigne par l'API """
    errors = []
    if room is not None and not room.get('reachable', True) :
        errors.append( "piece injoignable" )
    # L'API ne documente pas de champ d'erreur pour les NRV : on remonte tout champ suspect non vide
    for source, data in ( ( "tete", module ), ( "piece", room or {} ) ) :
        for key, value in data.items() :
            if any( k in key.lower() for k in ERROR_KEYWORDS ) and value not in ( None, False, 0, "", [], {}, "ok", "OK" ) :
                errors.append( source + " : " + key + " = " + str( value ) )
    return errors

homes = lnetatmo.HomesData(authorization)
for home in homes.rawData :
    valves = { m['id'] : m for m in home.get('modules', []) if m.get('type') == 'NRV' }
    if not valves :
        continue
    status = lnetatmo.HomeStatus(authorization, home['id'])
    rooms = { r['id'] : r for r in status.rooms }
    for module in status.modules :
        if module['id'] not in valves :
            continue
        name = valves[module['id']].get('name', module['id'])
        if not module.get('reachable', False) :
            sendMail( "[Netatmo] Tete thermostatique " + name + " injoignable !", "Injoignable. Sa batterie etait a " + str( module.get('battery_state', 'inconnu') ) + "." )
            continue
        errors = valveErrors( module, rooms.get( valves[module['id']].get('room_id') ) )
        if errors :
            sendMail( "[Netatmo] Tete thermostatique " + name + " en erreur !", "<br>".join( errors ) )
        if module.get('battery_state') in LOW_BATTERY_STATES :
            sendMail( "[Netatmo] Remplacer les piles de la tete thermostatique " + name, "Sa batterie est a " + str( module['battery_state'] ) + " (" + str( module.get('battery_level', '?') ) + " mV) !" )
sys.exit()
