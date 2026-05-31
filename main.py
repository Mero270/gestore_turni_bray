import streamlit as st
import sqlite3
import pandas as pd
import altair as alt
from datetime import datetime, timedelta
import os

# ==========================================
# 1. CONFIGURAZIONE PAGINA & DESIGN PREMIUM
# ==========================================
st.set_page_config(page_title="Plancia Turni Pub", layout="centered", page_icon="🍺")

# --- STILE CSS AD ALTO CONTRASTO (Risolve la visibilità su Mobile e Dark Mode) ---
st.markdown("""
    <style>
    /* Sfondo generale chiaro e pulito */
    .stApp, [data-testid="stAppViewContainer"] {
        background-color: #f1f5f9 !important;
    }
    
    [data-testid="stHeader"] {
        background-color: transparent !important;
    }
    
    /* Box bianchi per i contenitori */
    div[data-testid="stVerticalBlockBorderWrapper"] {
        background-color: #ffffff !important;
        box-shadow: 0 4px 12px rgba(15, 23, 42, 0.05) !important;
        border: 1px solid #e2e8f0 !important;
        border-radius: 12px !important;
        padding: 20px !important;
    }

    /* Forza testo scuro assoluto ovunque nelle parti chiare */
    .stApp h1, .stApp h2, .stApp h3, .stApp subheader, 
    .stApp p, .stApp label, .stApp span, .stApp div[data-testid="stWidgetLabel"] p {
        color: #0f172a !important;
    }
    
    /* Assicura la perfetta visibilità del contatore delle Ore Totali */
    div[data-testid="stMetricValue"] {
        font-size: 36px !important;
        color: #16a34a !important;
        font-weight: 800 !important;
    }
    div[data-testid="stMetricLabel"] p {
        color: #475569 !important;
        font-weight: 600 !important;
    }
    
    /* Pulsanti grandi e facili da tappare sullo schermo del telefono */
    div.stButton > button {
        background-color: #d97706 !important;
        color: #ffffff !important;
        font-weight: bold !important;
        border-radius: 8px !important;
        border: none !important;
        padding: 12px 20px !important;
        width: 100% !important;
        box-shadow: 0 4px 6px rgba(217, 119, 6, 0.15);
    }

    /* Dimensione delle scritte dei Tab aumentata per le dita */
    .stTabs [data-baseweb="tab"] {
        font-size: 16px !important;
        font-weight: bold !important;
        padding: 12px 14px !important;
    }
    </style>
""", unsafe_allow_html=True)


# ==========================================
# 2. LOGICA DEL DATABASE
# ==========================================
def ottieni_connessione():
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    db_path = os.path.join(BASE_DIR, 'pub_turni.db')
    return sqlite3.connect(db_path)

def carica_dipendenti():
    conn = ottieni_connessione()
    df = pd.read_sql_query("SELECT id, nome, ruolo FROM dipendenti", conn)
    conn.close()
    return df

def carica_turni():
    conn = ottieni_connessione()
    query = """
        SELECT t.id, d.nome AS Dipendente, t.data AS Data, t.ora_inizio AS [Ora Inizio], t.ora_fine AS [Ora Fine]
        FROM turni t
        JOIN dipendenti d ON t.dipendente_id = d.id
    """
    df = pd.read_sql_query(query, conn)
    conn.close()
    
    # Se il database è vuoto, restituiamo un DataFrame vuoto senza forzare indici
    if df.empty:
        return pd.DataFrame(columns=['id', 'Dipendente', 'Data', 'Ora Inizio', 'Ora Fine', 'Data_dt', 'Ore Svolte', 'Giorno', 'Giorno_Num'])
    
    # Se ci sono dati, procediamo con il calcolo
    df['Data_dt'] = pd.to_datetime(df['Data'])
    
    def calcola_ore(row):
        fmt = "%H:%M"
        t_inizio = datetime.strptime(row['Ora Inizio'], fmt)
        t_fine = datetime.strptime(row['Ora Fine'], fmt)
        if t_fine < t_inizio:
            t_fine += timedelta(days=1)
        differenza = t_fine - t_inizio
        return differenza.total_seconds() / 3600

    df['Ore Svolte'] = df.apply(calcola_ore, axis=1)
    
    giorni_ita = {0: 'Lunedì', 1: 'Martedì', 2: 'Mercoledì', 3: 'Giovedì', 4: 'Venerdì', 5: 'Sabato', 6: 'Domenica'}
    df['Giorno'] = df['Data_dt'].dt.weekday.map(giorni_ita)
    df['Giorno_Num'] = df['Data_dt'].dt.weekday
    
    df = df.sort_values(by=['Giorno_Num', 'Data_dt', 'Ora Inizio', 'Dipendente'], ascending=[True, True, True, True])
    
    return df

def salva_o_unisci_turno(dipendente_id, data, ora_inizio_nuovo, ora_fine_nuovo):
    conn = ottieni_connessione()
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT id, ora_inizio, ora_fine FROM turni 
        WHERE dipendente_id = ? AND data = ?
    """, (int(dipendente_id), data))
    turni_esistenti = cursor.fetchall()
    
    if not turni_esistenti:
        cursor.execute("""
            INSERT INTO turni (dipendente_id, data, ora_inizio, ora_fine)
            VALUES (?, ?, ?, ?)
        """, (dipendente_id, data, ora_inizio_nuovo, ora_fine_nuovo))
        conn.commit()
        conn.close()
        return "aggiunto"
    
    id_esistente, o_inz, o_fn = turni_esistenti[0]
    
    if o_inz == "19:00" and o_fn == "02:00":
        conn.close()
        return "esiste_gia"
        
    if o_inz == "19:00" and o_fn == "21:00" and ora_inizio_nuovo == "21:00" and ora_fine_nuovo == "02:00":
        cursor.execute("UPDATE turni SET ora_inizio='19:00', ora_fine='02:00' WHERE id=?", (id_esistente,))
        conn.commit()
        conn.close()
        return "unito"
        
    if o_inz == "21:00" and o_fn == "02:00" and ora_inizio_nuovo == "19:00" and ora_fine_nuovo == "21:00":
        cursor.execute("UPDATE turni SET ora_inizio='19:00', ora_fine='02:00' WHERE id=?", (id_esistente,))
        conn.commit()
        conn.close()
        return "unito"
        
    if (o_inz == ora_inizio_nuovo and o_fn == ora_fine_nuovo) or (ora_inizio_nuovo == "19:00" and ora_fine_nuovo == "02:00"):
        cursor.execute("UPDATE turni SET ora_inizio='19:00', ora_fine='02:00' WHERE id=?", (id_esistente,))
        conn.commit()
        conn.close()
        return "unito" if (ora_inizio_nuovo == "19:00" and ora_fine_nuovo == "02:00") else "esiste_gia"
        
    conn.close()
    return "esiste_gia"

def elimina_turno(turno_id):
    conn = ottieni_connessione()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM turni WHERE id = ?", (int(turno_id),))
    conn.commit()
    conn.close()


# ==========================================
# 3. GENERAZIONE TABELLONE MATRICE
# ==========================================
def costruisci_tabellone_grafico(df, df_dip):
    if df.empty:
        return pd.DataFrame()
    
    df_ordinato = df.sort_values(by=['Data_dt', 'Ora Inizio'])
    df_ordinato['Colonna_Data'] = df_ordinato['Giorno'].str[:3] + " " + df_ordinato['Data_dt'].dt.strftime('%d/%m')
    
    colonne_date = df_ordinato['Colonna_Data'].unique().tolist()
    lista_dipendenti = sorted(df_dip['nome'].tolist())
    
    matrice = pd.DataFrame("-", index=lista_dipendenti, columns=colonne_date)
    
    for _, row in df_ordinato.iterrows():
        dip = row['Dipendente']
        col_data = row['Colonna_Data']
        inz = row['Ora Inizio']
        fn = row['Ora Fine']
        
        if inz == "19:00" and fn == "21:00":
            sh = "🌅 Ape"
        elif inz == "21:00" and fn == "02:00":
            sh = "🌌 Sera"
        elif inz == "19:00" and fn == "02:00":
            sh = "🍻 Full"
        else:
            sh = f"⏰ {inz}-{fn}"
            
        if col_data in matrice.columns and dip in matrice.index:
            if matrice.at[dip, col_data] == "-":
                matrice.at[dip, col_data] = sh
            else:
                matrice.at[dip, col_data] += f" | {sh}"
                
    return matrice


# --- FUNZIONE STYLING AVANZATO PER IL TABELLONE MATRICE ---
def stile_celle_tabellone(val):
    # Stile di base per dare l'effetto cella scura premium ben definita
    base_css = 'font-weight: 700; text-align: center; border: 1px solid #334155; font-size: 14px; padding: 10px;'
    
    if val == "-":
        # Cella vuota: sfondo scuro profondo e testo spento
        return f'{base_css} background-color: #0f172a; color: #475569;'
    elif "Ape" in val:
        # Aperitivo: Sfondo scuro e testo Arancione/Ambra caldo
        return f'{base_css} background-color: #1e293b; color: #f59e0b;'
    elif "Sera" in val:
        # Sera: Sfondo scuro e testo Blu Neon nitido
        return f'{base_css} background-color: #1e293b; color: #3b82f6;'
    elif "Full" in val:
        # Full: Sfondo scuro e testo Verde Smeraldo brillante
        return f'{base_css} background-color: #1e293b; color: #10b981;'
    else:
        # Turni generici/personalizzati: testo bianco
        return f'{base_css} background-color: #1e293b; color: #f8fafc;'


# ==========================================
# 4. ENGINE APP & FILTRI GLOBALI
# ==========================================
st.title("🍻 Gestione Turni Pub")

df_turni = carica_turni()
try:
    df_dipendenti = carica_dipendenti()
except Exception:
    conn = ottieni_connessione()
    df_dipendenti = pd.read_sql_query("SELECT id, nome FROM dipendenti", conn)
    conn.close()

with st.container(border=True):
    st.markdown("### 🔍 Imposta i Filtri di Visualizzazione")
    f_col1, f_col2 = st.columns(2)
    with f_col1:
        filtro_periodo = st.selectbox("📅 Seleziona Periodo", ["Questa settimana", "Oggi e futuri", "Tutti i turni"])
    with f_col2:
        opzioni_dipendenti = ["Tutti"] + df_dipendenti['nome'].tolist()
        filtro_persona = st.selectbox("👤 Filtra per Staff", opzioni_dipendenti)

# Applicazione dei filtri al dataset globale
df_filtrato = df_turni.copy()
oggi = pd.to_datetime(datetime.now().date())

if filtro_periodo == "Questa settimana":
    inizio_settimana = oggi - timedelta(days=oggi.weekday())
    fine_settimana = inizio_settimana + timedelta(days=6)
    df_filtrato = df_filtrato[(df_filtrato['Data_dt'] >= inizio_settimana) & (df_filtrato['Data_dt'] <= fine_settimana)]
elif filtro_periodo == "Oggi e futuri":
    df_filtrato = df_filtrato[df_filtrato['Data_dt'] >= oggi]
    
if filtro_persona != "Tutti":
    df_filtrato = df_filtrato[df_filtrato['Dipendente'] == filtro_persona]

st.markdown("---")

# Navigation Tabs
tab_tabellone, tab_inserimento, tab_statistiche = st.tabs(["📊 Tabellone", "📝 Nuovo Turno", "📈 Statistiche"])


# ==========================================
# SCHEDA 1: TABELLONE GRAFICO COMPATTO
# ==========================================
with tab_tabellone:
    st.subheader("🗓️ Quadro Orari Generale")
    
    if df_filtrato.empty:
        st.info("Nessun turno in programma con i filtri selezionati.")
    else:
        tabellone_visivo = costruisci_tabellone_grafico(df_filtrato, df_dipendenti)
        
        # Applicazione sicura dello stile condizionale (supporta sia vecchie che nuove versioni di Pandas)
        try:
            tabellone_stilizzato = tabellone_visivo.style.map(stile_celle_tabellone)
        except AttributeError:
            tabellone_stilizzato = tabellone_visivo.style.applymap(stile_celle_tabellone)
            
        # Visualizzazione della tabella stilizzata a tutta larghezza
        st.dataframe(tabellone_stilizzato, use_container_width=True)
        
        st.markdown("<br>", unsafe_allow_html=True)
        
        with st.expander("🗑️ Vuoi eliminare un turno? Clicca qui"):
            st.markdown("**Seleziona il turno che desideri cancellare dal tabellone:**")
            opzioni_elimina = {
                f"{row['Giorno']} {pd.to_datetime(row['Data']).strftime('%d/%m')} - {row['Dipendente']} ({row['Ora Inizio']}-{row['Ora Fine']})": row['id']
                for _, row in df_filtrato.iterrows()
            }
            if opzioni_elimina:
                turno_da_eliminare = st.selectbox(
                    "Seleziona il turno da rimuovere", 
                    options=list(opzioni_elimina.keys()), 
                    key="chiave_pulita_elimina",
                    label_visibility="collapsed"
                )
                if st.button("❌ Conferma Rimozione Turno", type="primary", key="btn_del", use_container_width=True):
                    id_target = opzioni_elimina[turno_da_eliminare]
                    elimina_turno(id_target)
                    st.toast("Turno rimosso correttamente!", icon="🗑️")
                    st.rerun()
            else:
                st.caption("Nessun turno disponibile per l'eliminazione.")


# ==========================================
# SCHEDA 2: INSERIMENTO TURNI
# ==========================================
with tab_inserimento:
    st.subheader("📝 Assegna Nuovo Turno")
    
    nome_selezionato = st.selectbox("👤 Seleziona Dipendente", df_dipendenti['nome'].tolist(), key="ins_n")
    id_dipendente = df_dipendenti[df_dipendenti['nome'] == nome_selezionato]['id'].values[0]
    
    data_turno = st.date_input("📆 Data del Turno", datetime.now(), key="ins_d")
    
    st.markdown("<br><b>⏰ Seleziona Fasce Orarie:</b>", unsafe_allow_html=True)
    spunta_aperitivo = st.checkbox("🌅 Aperitivo (19:00 - 21:00)", key="chk_ap")
    spunta_sera = st.checkbox("🌌 Sera (21:00 - 02:00)", key="chk_se")
    
    if spunta_aperitivo and spunta_sera:
        st.info("💡 **Rilevato: Turno Completo (19:00 - 02:00)**\nIl sistema unirà automaticamente le fasce orarie in un'unica voce pulita.")
        inizio_str, fine_str = "19:00", "02:00"
    elif spunta_aperitivo:
        inizio_str, fine_str = "19:00", "21:00"
    elif spunta_sera:
        inizio_str, fine_str = "21:00", "02:00"
    else:
        inizio_str, fine_str = None, None
    
    st.write("") 
    if st.button("🚀 Registra Turno", key="btn_save"):
        if not inizio_str:
            st.error("Per favore, spunta almeno una fascia oraria prima di salvare!")
        else:
            data_str = data_turno.strftime("%Y-%m-%d")
            risultato = salva_o_unisci_turno(int(id_dipendente), data_str, inizio_str, fine_str)
            
            if risultato == "aggiunto":
                st.toast(f"Turno di {nome_selezionato} registrato!", icon="✔️")
                st.rerun()
            elif risultato == "unito":
                st.toast(f"Fasce unite! Turno completo impostato per {nome_selezionato} 🍻", icon="🔄")
                st.rerun()
            elif risultato == "esiste_gia":
                st.error(f"Fascia oraria già occupata per {nome_selezionato} in questa data.")


# ==========================================
# SCHEDA 3: STATISTICHE (ALTAIR CHART PRO)
# ==========================================
with tab_statistiche:
    st.subheader("📊 Resoconto Ore di Lavoro")
    
    if not df_filtrato.empty:
        totale_ore_visibili = df_filtrato['Ore Svolte'].sum()
        
        st.metric(label="Totalizzatore Ore Attive", value=f"{int(totale_ore_visibili)} ore")
        st.caption("Il calcolo risponde istantaneamente ai filtri (Periodo / Staff) impostati in alto.")
        
        st.markdown("---")
        
        # Elaborazione dati per il grafico
        ore_per_persona = df_filtrato.groupby('Dipendente')['Ore Svolte'].sum().reset_index()
        ore_per_persona['Ore Svolte'] = ore_per_persona['Ore Svolte'].astype(int)
        
        # Calcolo dinamico del soffitto grafico (+20% di spazio vuoto sopra la colonna più alta)
        max_ore = ore_per_persona['Ore Svolte'].max()
        soffitto_grafico = int(max_ore * 1.2) if max_ore > 0 else 10
        
        st.markdown("**📈 Carico di lavoro dello Staff (Ore Totali)**")
        
        # Istogramma Altair personalizzato (Bordi arrotondati e padding superiore)
        chart = alt.Chart(ore_per_persona).mark_bar(
            cornerRadiusTopLeft=8,   # Arrotondamento angolo superiore sinistro
            cornerRadiusTopRight=8,  # Arrotondamento angolo superiore destro
            color='#d97706'          # Colore Ambra Caldo coerente con il brand
        ).encode(
            x=alt.X('Dipendente', sort='-y', axis=alt.Axis(labelAngle=0, title=None)),
            y=alt.Y('Ore Svolte', 
                    scale=alt.Scale(domain=[0, soffitto_grafico]), # Crea lo spazio vuoto in alto
                    axis=alt.Axis(grid=False, title='Ore Svolte')),
            tooltip=['Dipendente', 'Ore Svolte']
        ).properties(height=350)
        
        st.altair_chart(chart, use_container_width=True)
    else:
        st.info("Nessun dato disponibile nel periodo selezionato per generare le statistiche.")

# ==========================================
# FOR RUN ==>>> streamlit run main.py
# ==========================================