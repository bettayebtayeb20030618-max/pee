"""
Application de Simulation Thermodynamique pour Centrale à Cycle Combiné (CCPP)
================================================================================
Auteur: Tayeb Bettayeb
Date: 20 Février 2026

Cette application modélise une centrale à cycle combiné comprenant:
- Cycle de Brayton (Turbine à Gaz)
- HRSG (Heat Recovery Steam Generator)
- Cycle de Rankine (Turbine à Vapeur)

Bibliothèques requises:
pip install streamlit coolprop numpy pandas matplotlib plotly
"""

import streamlit as st
import numpy as np
import pandas as pd
from CoolProp.CoolProp import PropsSI
import matplotlib.pyplot as plt
import plotly.graph_objects as go
from dataclasses import dataclass
from typing import Dict, List, Tuple

# ============================================================================
# CLASSES DE DONNÉES POUR LES POINTS THERMODYNAMIQUES
# ============================================================================

@dataclass
class PointThermodynamique:
    """Stocke les propriétés thermodynamiques d'un point du cycle"""
    nom: str
    T: float  # Température (K)
    P: float  # Pression (Pa)
    h: float  # Enthalpie spécifique (J/kg)
    s: float  # Entropie spécifique (J/kg·K)
    phase: str = ""  # Phase du fluide
    
    def to_dict(self) -> Dict:
        """Convertit en dictionnaire pour affichage"""
        return {
            'Point': self.nom,
            'T (°C)': round(self.T - 273.15, 2),
            'P (bar)': round(self.P / 1e5, 2),
            'h (kJ/kg)': round(self.h / 1e3, 2),
            's (kJ/kg·K)': round(self.s / 1e3, 4),
            'Phase': self.phase
        }

# ============================================================================
# CLASSE POUR LE CYCLE DE BRAYTON (TURBINE À GAZ)
# ============================================================================

class CycleBrayton:
    """
    Modélise le cycle de Brayton avec compression, combustion et détente
    Utilise de l'air comme fluide de travail
    """
    
    def __init__(self, r_p: float, TIT: float, eta_c: float, eta_t: float,
                 T_amb: float = 288.15, P_amb: float = 101325):
        """
        Paramètres:
        -----------
        r_p : Rapport de compression
        TIT : Température d'entrée turbine (K)
        eta_c : Rendement isentropique du compresseur
        eta_t : Rendement isentropique de la turbine
        T_amb : Température ambiante (K)
        P_amb : Pression ambiante (Pa)
        """
        self.r_p = r_p
        self.TIT = TIT
        self.eta_c = eta_c
        self.eta_t = eta_t
        self.T_amb = T_amb
        self.P_amb = P_amb
        self.points = {}
        self.m_air = 1.0  # Débit massique unitaire (kg/s)
        
    def calculer_cycle(self) -> Dict[str, PointThermodynamique]:
        """Calcule tous les points du cycle de Brayton"""
        
        # Point 1: Entrée compresseur (air ambiant)
        P1 = self.P_amb
        T1 = self.T_amb
        h1 = PropsSI('H', 'T', T1, 'P', P1, 'Air')
        s1 = PropsSI('S', 'T', T1, 'P', P1, 'Air')
        self.points['1'] = PointThermodynamique('1 - Entrée Compresseur', T1, P1, h1, s1, 'Air')
        
        # Point 2: Sortie compresseur
        P2 = P1 * self.r_p
        
        # Point 2s: Compression isentropique idéale
        T2s = PropsSI('T', 'P', P2, 'S', s1, 'Air')
        h2s = PropsSI('H', 'T', T2s, 'P', P2, 'Air')
        
        # Point 2: Compression réelle avec rendement
        h2 = h1 + (h2s - h1) / self.eta_c
        T2 = PropsSI('T', 'P', P2, 'H', h2, 'Air')
        s2 = PropsSI('S', 'T', T2, 'P', P2, 'Air')
        self.points['2'] = PointThermodynamique('2 - Sortie Compresseur', T2, P2, h2, s2, 'Air comprimé')
        
        # Point 3: Entrée turbine (après combustion)
        P3 = P2 * 0.97  # Perte de charge dans la chambre de combustion (3%)
        T3 = self.TIT
        h3 = PropsSI('H', 'T', T3, 'P', P3, 'Air')
        s3 = PropsSI('S', 'T', T3, 'P', P3, 'Air')
        self.points['3'] = PointThermodynamique('3 - Entrée Turbine (TIT)', T3, P3, h3, s3, 'Gaz chauds')
        
        # Point 4: Sortie turbine
        P4 = self.P_amb * 1.02  # Légère contre-pression
        
        # Point 4s: Détente isentropique idéale
        T4s = PropsSI('T', 'P', P4, 'S', s3, 'Air')
        h4s = PropsSI('H', 'T', T4s, 'P', P4, 'Air')
        
        # Point 4: Détente réelle avec rendement
        h4 = h3 - self.eta_t * (h3 - h4s)
        T4 = PropsSI('T', 'P', P4, 'H', h4, 'Air')
        s4 = PropsSI('S', 'T', T4, 'P', P4, 'Air')
        self.points['4'] = PointThermodynamique('4 - Sortie Turbine GT', T4, P4, h4, s4, 'Gaz échappement')
        
        return self.points
    
    def calculer_performances(self) -> Dict[str, float]:
        """Calcule les performances du cycle de Brayton"""
        h1, h2, h3, h4 = [self.points[str(i)].h for i in range(1, 5)]
        
        # Travail du compresseur (consommé)
        W_comp = self.m_air * (h2 - h1)
        
        # Chaleur ajoutée par combustion
        Q_in = self.m_air * (h3 - h2)
        
        # Travail de la turbine (produit)
        W_turb = self.m_air * (h3 - h4)
        
        # Travail net du cycle de Brayton
        W_net_brayton = W_turb - W_comp
        
        # Rendement du cycle de Brayton
        eta_brayton = W_net_brayton / Q_in if Q_in > 0 else 0
        
        return {
            'W_comp': W_comp / 1e6,  # MW
            'W_turb': W_turb / 1e6,  # MW
            'W_net_brayton': W_net_brayton / 1e6,  # MW
            'Q_in': Q_in / 1e6,  # MW
            'eta_brayton': eta_brayton * 100,  # %
            'T_exhaust': self.points['4'].T  # K (pour HRSG)
        }

# ============================================================================
# CLASSE POUR LE HRSG (HEAT RECOVERY STEAM GENERATOR)
# ============================================================================

class HRSG:
    """
    Modélise le générateur de vapeur à récupération de chaleur
    Transfert de chaleur des gaz d'échappement vers le cycle Rankine
    """
    
    def __init__(self, T_gaz_entree: float, P_gaz: float, m_gaz: float,
                 P_vapeur: float, pinch_point: float = 10.0, approach_point: float = 8.0):
        """
        Paramètres:
        -----------
        T_gaz_entree : Température des gaz d'échappement GT (K)
        P_gaz : Pression des gaz (Pa)
        m_gaz : Débit massique des gaz (kg/s)
        P_vapeur : Pression de vaporisation (Pa)
        pinch_point : Différence minimale de température à l'évaporateur (K)
        approach_point : Différence de température à l'économiseur (K)
        """
        self.T_gaz_entree = T_gaz_entree
        self.P_gaz = P_gaz
        self.m_gaz = m_gaz
        self.P_vapeur = P_vapeur
        self.pinch_point = pinch_point
        self.approach_point = approach_point
        self.T_sat = PropsSI('T', 'P', P_vapeur, 'Q', 0, 'Water')  # Température de saturation
        
    def calculer_transfert_chaleur(self) -> Dict[str, float]:
        """
        Calcule le transfert de chaleur et le débit de vapeur produit
        Utilise les concepts de Pinch Point et Approach Point
        """
        
        # Propriétés des gaz d'échappement à l'entrée du HRSG
        h_gaz_in = PropsSI('H', 'T', self.T_gaz_entree, 'P', self.P_gaz, 'Air')
        
        # Température des gaz au pinch point
        T_gaz_pinch = self.T_sat + self.pinch_point
        
        # Température de sortie du HRSG (limite basse pour éviter condensation acide)
        T_gaz_out = 120 + 273.15  # 120°C
        h_gaz_out = PropsSI('H', 'T', T_gaz_out, 'P', self.P_gaz, 'Air')
        
        # Chaleur totale disponible des gaz d'échappement
        Q_disponible = self.m_gaz * (h_gaz_in - h_gaz_out)
        
        # Efficacité du HRSG (pertes thermiques ~2%)
        eta_hrsg = 0.98
        Q_recuperee = Q_disponible * eta_hrsg
        
        return {
            'Q_recuperee': Q_recuperee / 1e6,  # MW
            'T_gaz_out': T_gaz_out,  # K
            'T_gaz_pinch': T_gaz_pinch,  # K
            'eta_hrsg': eta_hrsg * 100  # %
        }

# ============================================================================
# CLASSE POUR LE CYCLE DE RANKINE (TURBINE À VAPEUR)
# ============================================================================

class CycleRankine:
    """
    Modélise le cycle de Rankine à un seul niveau de pression
    Utilise l'eau/vapeur comme fluide de travail
    """
    
    def __init__(self, P_haute: float, Q_hrsg: float, eta_turbine: float = 0.88,
                 eta_pompe: float = 0.75, P_condenseur: float = 5000):
        """
        Paramètres:
        -----------
        P_haute : Pression haute du cycle (Pa)
        Q_hrsg : Chaleur récupérée du HRSG (W)
        eta_turbine : Rendement isentropique de la turbine vapeur
        eta_pompe : Rendement isentropique de la pompe
        P_condenseur : Pression du condenseur (Pa)
        """
        self.P_haute = P_haute
        self.Q_hrsg = Q_hrsg
        self.eta_turbine = eta_turbine
        self.eta_pompe = eta_pompe
        self.P_condenseur = P_condenseur
        self.points = {}
        
    def calculer_cycle(self) -> Dict[str, PointThermodynamique]:
        """Calcule tous les points du cycle de Rankine"""
        
        # Point 5: Sortie condenseur / Entrée pompe (liquide saturé)
        P5 = self.P_condenseur
        T5 = PropsSI('T', 'P', P5, 'Q', 0, 'Water')
        h5 = PropsSI('H', 'P', P5, 'Q', 0, 'Water')
        s5 = PropsSI('S', 'P', P5, 'Q', 0, 'Water')
        self.points['5'] = PointThermodynamique('5 - Sortie Condenseur', T5, P5, h5, s5, 'Liquide saturé')
        
        # Point 6: Sortie pompe
        P6 = self.P_haute
        
        # Point 6s: Compression isentropique idéale
        h6s = PropsSI('H', 'P', P6, 'S', s5, 'Water')
        
        # Point 6: Compression réelle avec rendement
        h6 = h5 + (h6s - h5) / self.eta_pompe
        T6 = PropsSI('T', 'P', P6, 'H', h6, 'Water')
        s6 = PropsSI('S', 'P', P6, 'H', h6, 'Water')
        self.points['6'] = PointThermodynamique('6 - Sortie Pompe', T6, P6, h6, s6, 'Liquide comprimé')
        
        # Point 7: Entrée turbine vapeur (vapeur saturée ou légèrement surchauffée)
        P7 = self.P_haute * 0.98  # Perte de charge dans le HRSG
        
        # On vise une vapeur saturée ou légèrement surchauffée
        T_sat_haute = PropsSI('T', 'P', P7, 'Q', 1, 'Water')
        T7 = T_sat_haute + 20  # 20K de surchauffe
        h7 = PropsSI('H', 'T', T7, 'P', P7, 'Water')
        s7 = PropsSI('S', 'T', T7, 'P', P7, 'Water')
        self.points['7'] = PointThermodynamique('7 - Entrée Turbine Vapeur', T7, P7, h7, s7, 'Vapeur surchauffée')
        
        # Calcul du débit de vapeur basé sur la chaleur disponible du HRSG
        self.m_vapeur = self.Q_hrsg / (h7 - h6) if (h7 - h6) > 0 else 0
        
        # Point 8: Sortie turbine vapeur
        P8 = self.P_condenseur
        
        # Point 8s: Détente isentropique idéale
        h8s = PropsSI('H', 'P', P8, 'S', s7, 'Water')
        
        # Point 8: Détente réelle avec rendement
        h8 = h7 - self.eta_turbine * (h7 - h8s)
        T8 = PropsSI('T', 'P', P8, 'H', h8, 'Water')
        s8 = PropsSI('S', 'P', P8, 'H', h8, 'Water')
        
        # Vérifier le titre de vapeur (doit être > 0.88 pour éviter l'érosion)
        x8 = PropsSI('Q', 'P', P8, 'H', h8, 'Water')
        phase_8 = f'Mélange liquide-vapeur (x={x8:.3f})'
        self.points['8'] = PointThermodynamique('8 - Sortie Turbine Vapeur', T8, P8, h8, s8, phase_8)
        
        return self.points
    
    def calculer_performances(self) -> Dict[str, float]:
        """Calcule les performances du cycle de Rankine"""
        h5, h6, h7, h8 = [self.points[str(i)].h for i in range(5, 9)]
        
        # Travail de la pompe (consommé)
        W_pompe = self.m_vapeur * (h6 - h5)
        
        # Travail de la turbine vapeur (produit)
        W_turb_vapeur = self.m_vapeur * (h7 - h8)
        
        # Travail net du cycle de Rankine
        W_net_rankine = W_turb_vapeur - W_pompe
        
        # Chaleur entrante (du HRSG)
        Q_in_rankine = self.m_vapeur * (h7 - h6)
        
        # Chaleur rejetée au condenseur
        Q_out = self.m_vapeur * (h8 - h5)
        
        # Rendement du cycle de Rankine
        eta_rankine = W_net_rankine / Q_in_rankine if Q_in_rankine > 0 else 0
        
        # Titre de vapeur à la sortie turbine
        x8 = PropsSI('Q', 'P', self.points['8'].P, 'H', h8, 'Water')
        
        return {
            'W_pompe': W_pompe / 1e6,  # MW
            'W_turb_vapeur': W_turb_vapeur / 1e6,  # MW
            'W_net_rankine': W_net_rankine / 1e6,  # MW
            'Q_in_rankine': Q_in_rankine / 1e6,  # MW
            'Q_out': Q_out / 1e6,  # MW
            'eta_rankine': eta_rankine * 100,  # %
            'm_vapeur': self.m_vapeur,  # kg/s
            'x8': x8  # Titre de vapeur
        }

# ============================================================================
# CLASSE PRINCIPALE POUR LA CENTRALE À CYCLE COMBINÉ
# ============================================================================

class CentraleCycleCombine:
    """
    Intègre le cycle de Brayton, HRSG et cycle de Rankine
    Calcule les performances globales de la centrale
    """
    
    def __init__(self, params: Dict):
        """Initialise la centrale avec les paramètres donnés"""
        self.params = params
        self.brayton = None
        self.hrsg = None
        self.rankine = None
        self.resultats = {}
        
    def simuler(self) -> Dict:
        """Effectue la simulation complète de la centrale"""
        
        # 1. Simulation du cycle de Brayton (GT)
        self.brayton = CycleBrayton(
            r_p=self.params['r_p'],
            TIT=self.params['TIT'],
            eta_c=self.params['eta_c'],
            eta_t=self.params['eta_t_gas'],
            T_amb=self.params['T_amb'],
            P_amb=self.params['P_amb']
        )
        points_brayton = self.brayton.calculer_cycle()
        perf_brayton = self.brayton.calculer_performances()
        
        # 2. Simulation du HRSG
        self.hrsg = HRSG(
            T_gaz_entree=perf_brayton['T_exhaust'],
            P_gaz=points_brayton['4'].P,
            m_gaz=self.brayton.m_air,
            P_vapeur=self.params['P_vapeur'],
            pinch_point=self.params['pinch_point'],
            approach_point=self.params['approach_point']
        )
        perf_hrsg = self.hrsg.calculer_transfert_chaleur()
        
        # 3. Simulation du cycle de Rankine (ST)
        self.rankine = CycleRankine(
            P_haute=self.params['P_vapeur'],
            Q_hrsg=perf_hrsg['Q_recuperee'] * 1e6,  # Conversion MW -> W
            eta_turbine=self.params['eta_t_steam'],
            eta_pompe=self.params['eta_pompe'],
            P_condenseur=self.params['P_condenseur']
        )
        points_rankine = self.rankine.calculer_cycle()
        perf_rankine = self.rankine.calculer_performances()
        
        # 4. Calcul des performances globales de la centrale
        W_net_total = perf_brayton['W_net_brayton'] + perf_rankine['W_net_rankine']
        Q_combustible = perf_brayton['Q_in']
        eta_global = (W_net_total / Q_combustible * 100) if Q_combustible > 0 else 0
        
        # Heat Rate (consommation spécifique) en kJ/kWh
        heat_rate = (Q_combustible * 3600) / W_net_total if W_net_total > 0 else 0
        
        # Stocker tous les résultats
        self.resultats = {
            'points_brayton': points_brayton,
            'points_rankine': points_rankine,
            'perf_brayton': perf_brayton,
            'perf_hrsg': perf_hrsg,
            'perf_rankine': perf_rankine,
            'W_net_total': W_net_total,
            'eta_global': eta_global,
            'heat_rate': heat_rate,
            'Q_combustible': Q_combustible
        }
        
        return self.resultats
    
    def obtenir_tableau_points(self) -> pd.DataFrame:
        """Génère un tableau récapitulatif de tous les points thermodynamiques"""
        points_liste = []
        
        # Points du cycle de Brayton
        for key in ['1', '2', '3', '4']:
            points_liste.append(self.resultats['points_brayton'][key].to_dict())
        
        # Points du cycle de Rankine
        for key in ['5', '6', '7', '8']:
            points_liste.append(self.resultats['points_rankine'][key].to_dict())
        
        return pd.DataFrame(points_liste)

# ============================================================================
# FONCTIONS DE VISUALISATION
# ============================================================================

def tracer_diagramme_ts(centrale: CentraleCycleCombine):
    """Trace le diagramme T-s pour les deux cycles"""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5))
    
    # Cycle de Brayton (T-s)
    points_b = centrale.resultats['points_brayton']
    T_brayton = [points_b[str(i)].T - 273.15 for i in range(1, 5)]
    T_brayton.append(T_brayton[0])  # Fermer le cycle
    s_brayton = [points_b[str(i)].s / 1e3 for i in range(1, 5)]
    s_brayton.append(s_brayton[0])
    
    ax1.plot(s_brayton, T_brayton, 'o-', linewidth=2, markersize=8, color='#FF6B35')
    ax1.set_xlabel('Entropie s (kJ/kg·K)', fontsize=11)
    ax1.set_ylabel('Température T (°C)', fontsize=11)
    ax1.set_title('Cycle de Brayton (Turbine à Gaz)', fontsize=12, fontweight='bold')
    ax1.grid(True, alpha=0.3)
    
    # Annoter les points
    labels_b = ['1', '2', '3', '4']
    for i, label in enumerate(labels_b):
        ax1.annotate(label, (s_brayton[i], T_brayton[i]), 
                    textcoords="offset points", xytext=(0,10), ha='center',
                    fontsize=10, fontweight='bold')
    
    # Cycle de Rankine (T-s)
    points_r = centrale.resultats['points_rankine']
    T_rankine = [points_r[str(i)].T - 273.15 for i in range(5, 9)]
    T_rankine.append(T_rankine[0])
    s_rankine = [points_r[str(i)].s / 1e3 for i in range(5, 9)]
    s_rankine.append(s_rankine[0])
    
    ax2.plot(s_rankine, T_rankine, 's-', linewidth=2, markersize=8, color='#004E89')
    ax2.set_xlabel('Entropie s (kJ/kg·K)', fontsize=11)
    ax2.set_ylabel('Température T (°C)', fontsize=11)
    ax2.set_title('Cycle de Rankine (Turbine à Vapeur)', fontsize=12, fontweight='bold')
    ax2.grid(True, alpha=0.3)
    
    # Annoter les points
    labels_r = ['5', '6', '7', '8']
    for i, label in enumerate(labels_r):
        ax2.annotate(label, (s_rankine[i], T_rankine[i]), 
                    textcoords="offset points", xytext=(0,10), ha='center',
                    fontsize=10, fontweight='bold')
    
    plt.tight_layout()
    return fig

def tracer_bilan_energetique(centrale: CentraleCycleCombine):
    """Trace un diagramme de Sankey du bilan énergétique"""
    res = centrale.resultats
    
    # Préparation des données pour le diagramme
    labels = [
        'Combustible',  # 0
        'Turbine à Gaz',  # 1
        'Gaz Échappement',  # 2
        'HRSG',  # 3
        'Turbine à Vapeur',  # 4
        'Condenseur',  # 5
        'Puissance Nette GT',  # 6
        'Puissance Nette ST',  # 7
        'Pertes HRSG'  # 8
    ]
    
    Q_comb = res['Q_combustible']
    W_gt = res['perf_brayton']['W_net_brayton']
    Q_exh = Q_comb - W_gt
    Q_hrsg = res['perf_hrsg']['Q_recuperee']
    Q_pertes_hrsg = Q_exh - Q_hrsg
    W_st = res['perf_rankine']['W_net_rankine']
    Q_cond = Q_hrsg - W_st
    
    fig = go.Figure(data=[go.Sankey(
        node=dict(
            pad=15,
            thickness=20,
            line=dict(color="black", width=0.5),
            label=labels,
            color=['#FF6B35', '#FFB319', '#F7931E', '#00A8E8', '#0077B6', '#90E0EF', '#06D6A0', '#06D6A0', '#DC143C']
        ),
        link=dict(
            source=[0, 0, 2, 2, 3, 3],
            target=[1, 2, 3, 8, 4, 5],
            value=[W_gt, Q_exh, Q_hrsg, Q_pertes_hrsg, W_st, Q_cond],
            color=['rgba(255, 107, 53, 0.4)', 'rgba(247, 147, 30, 0.4)', 
                   'rgba(0, 168, 232, 0.4)', 'rgba(220, 20, 60, 0.4)',
                   'rgba(0, 119, 182, 0.4)', 'rgba(144, 224, 239, 0.4)']
        )
    )])
    
    fig.update_layout(
        title_text="Bilan Énergétique de la Centrale à Cycle Combiné",
        font_size=11,
        height=500
    )
    
    return fig

# ============================================================================
# APPLICATION STREAMLIT
# ============================================================================

def main():
    """Fonction principale de l'application Streamlit"""
    
    # Configuration de la page
    st.set_page_config(
        page_title="Simulation CCPP",
        page_icon="⚡",
        layout="wide",
        initial_sidebar_state="expanded"
    )
    
    # Titre principal
    st.title("⚡ Simulation Thermodynamique - Centrale à Cycle Combiné (CCPP)")
    st.markdown("---")
    
    # ========================================================================
    # BARRE LATÉRALE : PARAMÈTRES D'ENTRÉE (number_input uniquement)
    # ========================================================================
    
    st.sidebar.markdown("---") 
    st.sidebar.markdown("""
    Réalisé par :
    * Bettayeb Hassen
    * Chachoua Rafik Amine
""")
    st.sidebar.header("⚙️ Paramètres de Simulation")
    
    st.sidebar.subheader("🔥 Cycle de Brayton (Turbine à Gaz)")
    r_p = st.sidebar.number_input(
        "Rapport de compression (r_p)",
        min_value=5.0,
        max_value=35.0,
        value=18.0,
        step=0.1,
        format="%.1f",
        help="Rapport entre la pression de sortie et d'entrée du compresseur"
    )
    
    TIT = st.sidebar.number_input(
        "Température d'entrée turbine - TIT (°C)",
        min_value=900.0,
        max_value=1700.0,
        value=1400.0,
        step=1.0,
        format="%.1f",
        help="Température des gaz à l'entrée de la turbine à gaz"
    )
    TIT_K = TIT + 273.15
    
    eta_c = st.sidebar.number_input(
        "Rendement isentropique compresseur (%)",
        min_value=70.0,
        max_value=98.0,
        value=87.0,
        step=0.1,
        format="%.2f"
    ) / 100
    
    eta_t_gas = st.sidebar.number_input(
        "Rendement isentropique turbine GT (%)",
        min_value=75.0,
        max_value=98.0,
        value=90.0,
        step=0.1,
        format="%.2f"
    ) / 100
    
    st.sidebar.subheader("♨️ HRSG (Générateur de Vapeur)")
    pinch_point = st.sidebar.number_input(
        "Pinch Point (°C)",
        min_value=3.0,
        max_value=25.0,
        value=10.0,
        step=0.5,
        format="%.1f",
        help="Différence minimale de température dans l'évaporateur"
    )
    
    approach_point = st.sidebar.number_input(
        "Approach Point (°C)",
        min_value=2.0,
        max_value=20.0,
        value=8.0,
        step=0.5,
        format="%.1f",
        help="Différence de température à l'économiseur"
    )
    
    st.sidebar.subheader("💨 Cycle de Rankine (Turbine à Vapeur)")
    P_vapeur = st.sidebar.number_input(
        "Pression de vapeur (bar)",
        min_value=20.0,
        max_value=150.0,
        value=80.0,
        step=1.0,
        format="%.1f",
        help="Pression de génération de vapeur dans le HRSG"
    ) * 1e5  # Conversion bar -> Pa
    
    P_condenseur = st.sidebar.number_input(
        "Pression condenseur (kPa)",
        min_value=2.0,
        max_value=20.0,
        value=5.0,
        step=0.1,
        format="%.2f",
        help="Pression de condensation (vide)"
    ) * 1e3  # Conversion kPa -> Pa
    
    eta_t_steam = st.sidebar.number_input(
        "Rendement isentropique turbine ST (%)",
        min_value=70.0,
        max_value=98.0,
        value=88.0,
        step=0.1,
        format="%.2f"
    ) / 100
    
    eta_pompe = st.sidebar.number_input(
        "Rendement isentropique pompe (%)",
        min_value=50.0,
        max_value=90.0,
        value=75.0,
        step=0.5,
        format="%.2f"
    ) / 100
    
    st.sidebar.subheader("🌡️ Conditions Ambiantes")
    T_amb = st.sidebar.number_input(
        "Température ambiante (°C)",
        min_value=-20.0,
        max_value=55.0,
        value=15.0,
        step=0.1,
        format="%.1f"
    ) + 273.15  # Conversion °C -> K
    
    P_amb = st.sidebar.number_input(
        "Pression ambiante (bar)",
        min_value=0.7,
        max_value=1.3,
        value=1.013,
        step=0.001,
        format="%.3f"
    ) * 1e5  # Conversion bar -> Pa
    
    # ========================================================================
    # SIMULATION AUTOMATIQUE À CHAQUE MODIFICATION
    # ========================================================================
    
    # Préparer les paramètres
    params = {
        'r_p': r_p,
        'TIT': TIT_K,
        'eta_c': eta_c,
        'eta_t_gas': eta_t_gas,
        'P_vapeur': P_vapeur,
        'P_condenseur': P_condenseur,
        'eta_t_steam': eta_t_steam,
        'eta_pompe': eta_pompe,
        'pinch_point': pinch_point,
        'approach_point': approach_point,
        'T_amb': T_amb,
        'P_amb': P_amb
    }
    
    # Créer et simuler la centrale (simulation automatique)
    with st.spinner("Calcul en cours..."):
        centrale = CentraleCycleCombine(params)
        resultats = centrale.simuler()
    
    # ========================================================================
    # AFFICHAGE DES RÉSULTATS PRINCIPAUX (MISE EN ÉVIDENCE)
    # ========================================================================
    
    st.header("📊 Résultats de Performance")
    
    # Métriques principales en colonnes (mise en évidence professionnelle)
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric(
            label="🔋 Puissance Nette Totale",
            value=f"{resultats['W_net_total']:.3f} MW",
            delta=None
        )
    
    with col2:
        st.metric(
            label="⚡ Rendement Global",
            value=f"{resultats['eta_global']:.3f} %",
            delta=None
        )
    
    with col3:
        st.metric(
            label="🔥 Heat Rate",
            value=f"{resultats['heat_rate']:.1f} kJ/kWh",
            delta=None
        )
    
    with col4:
        st.metric(
            label="📥 Consommation Combustible",
            value=f"{resultats['Q_combustible']:.3f} MW",
            delta=None
        )
    
    st.markdown("---")
    
    # ========================================================================
    # PERFORMANCES DÉTAILLÉES PAR COMPOSANT
    # ========================================================================
    
    st.header("🔍 Performances Détaillées par Composant")
    
    tab1, tab2, tab3 = st.tabs(["🔥 Turbine à Gaz", "♨️ HRSG", "💨 Turbine à Vapeur"])
    
    with tab1:
        st.subheader("Cycle de Brayton (Turbine à Gaz)")
        col1, col2 = st.columns(2)
        
        with col1:
            st.metric("Travail Compresseur", f"{resultats['perf_brayton']['W_comp']:.3f} MW")
            st.metric("Travail Turbine GT", f"{resultats['perf_brayton']['W_turb']:.3f} MW")
            st.metric("Travail Net GT", f"{resultats['perf_brayton']['W_net_brayton']:.3f} MW")
        
        with col2:
            st.metric("Chaleur Combustion", f"{resultats['perf_brayton']['Q_in']:.3f} MW")
            st.metric("Rendement Cycle Brayton", f"{resultats['perf_brayton']['eta_brayton']:.3f} %")
            st.metric("Température Échappement", f"{resultats['perf_brayton']['T_exhaust']-273.15:.2f} °C")
    
    with tab2:
        st.subheader("HRSG (Heat Recovery Steam Generator)")
        col1, col2 = st.columns(2)
        
        with col1:
            st.metric("Chaleur Récupérée", f"{resultats['perf_hrsg']['Q_recuperee']:.3f} MW")
            st.metric("Efficacité HRSG", f"{resultats['perf_hrsg']['eta_hrsg']:.2f} %")
        
        with col2:
            st.metric("Température Gaz Sortie HRSG", f"{resultats['perf_hrsg']['T_gaz_out']-273.15:.2f} °C")
            st.metric("Température Gaz Pinch Point", f"{resultats['perf_hrsg']['T_gaz_pinch']-273.15:.2f} °C")
    
    with tab3:
        st.subheader("Cycle de Rankine (Turbine à Vapeur)")
        col1, col2 = st.columns(2)
        
        with col1:
            st.metric("Travail Pompe", f"{resultats['perf_rankine']['W_pompe']:.4f} MW")
            st.metric("Travail Turbine ST", f"{resultats['perf_rankine']['W_turb_vapeur']:.3f} MW")
            st.metric("Travail Net ST", f"{resultats['perf_rankine']['W_net_rankine']:.3f} MW")
            st.metric("Débit Vapeur", f"{resultats['perf_rankine']['m_vapeur']:.3f} kg/s")
        
        with col2:
            st.metric("Chaleur Entrante (HRSG)", f"{resultats['perf_rankine']['Q_in_rankine']:.3f} MW")
            st.metric("Chaleur Rejetée (Condenseur)", f"{resultats['perf_rankine']['Q_out']:.3f} MW")
            st.metric("Rendement Cycle Rankine", f"{resultats['perf_rankine']['eta_rankine']:.3f} %")
            st.metric("Titre Vapeur Sortie ST", f"{resultats['perf_rankine']['x8']:.4f}")
            
            # Avertissement si titre trop faible
            if resultats['perf_rankine']['x8'] < 0.88:
                st.warning("⚠️ Titre de vapeur < 0.88 : Risque d'érosion des aubes")
    
    st.markdown("---")
    
    # ========================================================================
    # TABLEAU DES POINTS THERMODYNAMIQUES
    # ========================================================================
    
    st.header("📋 Tableau Récapitulatif des Points Thermodynamiques")
    
    df_points = centrale.obtenir_tableau_points()
    st.dataframe(df_points, use_container_width=True, height=350)
    
    # Bouton de téléchargement CSV
    csv = df_points.to_csv(index=False).encode('utf-8')
    st.download_button(
        label="📥 Télécharger le tableau (CSV)",
        data=csv,
        file_name='points_thermodynamiques_ccpp.csv',
        mime='text/csv'
    )
    
    st.markdown("---")
    
    # ========================================================================
    # DIAGRAMMES ET VISUALISATIONS
    # ========================================================================
    
    st.header("📈 Visualisations")
    
    # Diagramme T-s
    st.subheader("Diagrammes Température-Entropie (T-s)")
    fig_ts = tracer_diagramme_ts(centrale)
    st.pyplot(fig_ts)
    
    st.markdown("---")
    
    # Diagramme de Sankey
    st.subheader("Bilan Énergétique (Diagramme de Sankey)")
    fig_sankey = tracer_bilan_energetique(centrale)
    st.plotly_chart(fig_sankey, use_container_width=True)

if __name__ == "__main__":
    main()
