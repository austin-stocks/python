# ##############################################################################
# Populate / update the Yahoo_Company_Info.csv (User_Files) for the tickers in
# the Tracklist, using yfinance.
#
# For each ticker in the Tracklist :
# 1. If the ticker is NOT in Yahoo_Company_Info.csv -> get the Company Name,
#    Sector and Industry from yfinance and add a new row (at the end of the file)
# 2. If the ticker IS in the file but one or more of Company_Name / Sector /
#    Industry is empty -> fill ONLY the empty fields from yfinance
# 3. If force_update = 1 -> every Tracklist ticker is re-fetched from yfinance
#    and Company_Name / Sector / Industry are overwritten with the latest Yahoo
#    values (useful when Yahoo renames a sector/industry).
#    Note : a field is never blanked out - if Yahoo returns nothing for a field,
#    the existing value is kept.
#
# yfinance failures never stop the script - the ticker is logged as a warning
# and listed in the summary at the end.
#
# Before writing, the current csv is copied to Yahoo_Company_Info_bak.csv
# (in User_Files). The file is written as UTF-8 (with BOM), same as Excel's
# "CSV UTF-8" Save As, so it opens cleanly in Excel.
# ##############################################################################

import os
import sys
import shutil
import logging
import pandas as pd
import yfinance as yf
# ##############################################################################

# =============================================================================
# Flags
# =============================================================================
# 0 : Only add missing tickers and fill empty fields (normal run)
# 1 : Re-fetch every Tracklist ticker and overwrite with latest Yahoo info
force_update = 1
# =============================================================================

# =============================================================================
# Define the various File names and Directory Paths to be used
# =============================================================================
dir_path = os.getcwd()
user_dir = "\\..\\" + "User_Files"
log_dir = "\\..\\..\\..\\Automation_Not_in_Git\\" + "Logs"
tracklist_file = "Tracklist.csv"
tracklist_file_full_path = dir_path + user_dir + "\\" + tracklist_file
company_info_file = "Yahoo_Company_Info.csv"
company_info_file_full_path = dir_path + user_dir + "\\" + company_info_file
company_info_bak_file_full_path = dir_path + user_dir + "\\" + "Yahoo_Company_Info_bak.csv"
# =============================================================================

# -----------------------------------------------------------------------------
# Logging
# -----------------------------------------------------------------------------
logging.basicConfig(level=logging.DEBUG,
                    format='%(asctime)s %(name)-12s %(levelname)-8s %(message)s',
                    datefmt='%m-%d %H:%M',
                    filename=dir_path + log_dir + "\\" + 'SC_Populate_Yahoo_Company_Info_log.txt',
                    filemode='w')
# define a Handler which writes INFO messages or higher to the sys.stderr
console = logging.StreamHandler()
console.setLevel(logging.INFO)
# set a format which is simpler for console use
formatter = logging.Formatter('%(name)-12s: %(levelname)-8s %(message)s')
# tell the handler to use this format
console.setFormatter(formatter)
# add the handler to the root logger
logging.getLogger('').addHandler(console)

# disable and enable global level logging
logging.disable(sys.maxsize)
logging.disable(logging.NOTSET)
# -----------------------------------------------------------------------------

logging.info("The version of yfinance is : " + str(yf.__version__))
logging.info("force_update is set to : " + str(force_update))

# -----------------------------------------------------------------------------
# Read the tracklist file
# -----------------------------------------------------------------------------
get_sp_holdings = 0
get_qqq_holdings = 0
get_ibd50_holdings = 0
if (get_sp_holdings == 1):
  ticker_source = 'SPY_Holdings.xlsx'
  tracklist_df = pd.read_excel(dir_path + user_dir + "\\" + ticker_source, sheet_name="SPY")
  ticker_list_unclean = tracklist_df['Identifier'].tolist()
  ticker_list = [x for x in ticker_list_unclean if str(x) != 'nan']
elif (get_qqq_holdings == 1):
  ticker_source = 'QQQ_Holdings.xlsx'
  tracklist_df = pd.read_excel(dir_path + user_dir + "\\" + ticker_source, sheet_name="QQQ")
  ticker_list_unclean = tracklist_df['HoldingsTicker'].tolist()
  ticker_list = [x for x in ticker_list_unclean if str(x) != 'nan']
elif (get_ibd50_holdings == 1):
  ticker_source = 'IBD50_Holdings.xlsx'
  tracklist_df = pd.read_excel(dir_path + user_dir + "\\" + ticker_source, sheet_name="IBD50")
  ticker_list_unclean = tracklist_df['Symbol'].tolist()
  ticker_list = [x for x in ticker_list_unclean if str(x) != 'nan']
else:
  # Read the tracklist and convert the read tickers into a list
  ticker_source = tracklist_file
  tracklist_df = pd.read_csv(tracklist_file_full_path)
  ticker_list_unclean = tracklist_df['Tickers'].tolist()
  ticker_list = [x for x in ticker_list_unclean if str(x) != 'nan']
logging.info("Read " + str(len(ticker_list)) + " tickers from " + ticker_source)
# -----------------------------------------------------------------------------

# -----------------------------------------------------------------------------
# Read the Yahoo Company Info csv
# keep_default_na=False, na_values=[''] -> only truly empty cells are treated
# as missing (so a ticker like "NA" is not turned into NaN)
# dtype=str -> everything stays text, so nothing gets reformatted on write
# -----------------------------------------------------------------------------
company_info_df = pd.read_csv(company_info_file_full_path, keep_default_na=False, na_values=[''], dtype=str)
company_info_df.set_index('Ticker', inplace=True)
logging.info("Read " + str(len(company_info_df)) + " tickers from " + company_info_file)
logging.info("")
info_cols = ['Company_Name', 'Sector', 'Industry']
# -----------------------------------------------------------------------------

def is_blank(val):
  # True if the value is missing (NaN/None) or just whitespace
  return (val is None) or pd.isna(val) or (str(val).strip() == "")

def get_yahoo_company_info(ticker):
  # Returns a dict {'Company_Name': .., 'Sector': .., 'Industry': ..}
  # Any field that Yahoo does not have is None.
  # Any yfinance/network error is raised to the caller.
  info = yf.Ticker(ticker).info
  if not info:
    info = {}
  # Record exactly what yfinance returned (goes to the log file only)
  logging.debug(str(ticker) + " : yfinance returned : "
                + "longName='"  + str(info.get('longName'))  + "', "
                + "shortName='" + str(info.get('shortName')) + "', "
                + "sector='"    + str(info.get('sector'))    + "', "
                + "industry='"  + str(info.get('industry'))  + "'"
                + ("" if info else "  (empty info returned)"))
  company_name = info.get('longName') or info.get('shortName')
  yahoo_vals = {'Company_Name': company_name,
                'Sector'      : info.get('sector'),
                'Industry'    : info.get('industry')}
  # Clean up - strip whitespace, empty string -> None
  for col in info_cols:
    if is_blank(yahoo_vals[col]):
      yahoo_vals[col] = None
    else:
      yahoo_vals[col] = str(yahoo_vals[col]).strip()
  return yahoo_vals

# -----------------------------------------------------------------------------
# Main loop over the tickers
# -----------------------------------------------------------------------------
# Each unique ticker lands in exactly one bucket, so the counts add up to the total
not_updated_count = 0   # found, left as is                    (force_update = 0)
filled_tickers = []     # found, empty fields filled from Yahoo (force_update = 0)
updated_tickers = []    # found, all fields set from Yahoo      (force_update = 1)
added_tickers = []      # not found, new row added
failed_tickers = []     # yfinance failed / returned nothing useful
missing_fields = []     # "TICKER (cols)" - Yahoo had no value; NOT a bucket, overlaps the above
processed = set()      # to skip duplicate tickers in the Tracklist
file_changed = False    # write the csv only if some value actually changed

def row_str(ticker):
  # "Name | Sector | Industry" as it now stands in the file (blank -> "")
  return " | ".join("" if is_blank(company_info_df.loc[ticker, col]) else str(company_info_df.loc[ticker, col]) for col in info_cols)

i = 1
for ticker_raw in ticker_list:
  ticker = str(ticker_raw).replace(" ", "").upper() # Remove all spaces from ticker_raw and convert to uppercase

  # Remove the "." from the ticker and replace by "-" as this is what Yahoo has
  if (ticker == "BRK.B"):
    ticker = "BRK-B"
  elif (ticker == "BF.B"):
    ticker = "BF-B"

  prefix = "Iteration no : " + f"{str(i) : <4}" + " : " + f"{ticker : <6}" + " : "
  i = i+1

  if (ticker in processed):
    logging.info(prefix + "Duplicate in Tracklist, already processed above")
    continue
  processed.add(ticker)

  in_file = ticker in company_info_df.index
  has_blanks = in_file and any(is_blank(company_info_df.loc[ticker, col]) for col in info_cols)

  if not in_file:
    status = "Not found in Yahoo_Company_Info"
  elif (force_update == 1):
    status = "Found in Yahoo_Company_Info"
  elif has_blanks:
    status = "Found in Yahoo_Company_Info, has empty fields"
  else:
    logging.info(prefix + "Found in Yahoo_Company_Info, not updated")
    not_updated_count += 1
    continue

  # Get the info from Yahoo - failure here should never stop the script
  try:
    yahoo_vals = get_yahoo_company_info(ticker)
  except Exception as e:
    logging.warning(prefix + status + " : FAILED : yfinance fetch failed (" + str(e) + ")")
    failed_tickers.append(ticker)
    continue

  if all(yahoo_vals[col] is None for col in info_cols):
    logging.warning(prefix + status + " : FAILED : yfinance returned no Name/Sector/Industry")
    failed_tickers.append(ticker)
    continue

  # If Yahoo is missing some fields, note it on the same line, as a WARNING,
  # and remember it for the summary
  missing_cols = [col for col in info_cols if yahoo_vals[col] is None]
  note = ""
  log_line = logging.info
  if missing_cols:
    note = "   [Yahoo has no " + ", ".join(missing_cols) + "]"
    log_line = logging.warning
    missing_fields.append(ticker + " (" + ", ".join(missing_cols) + ")")

  if not in_file:
    # New ticker - add it at the end of the file
    company_info_df.loc[ticker] = [yahoo_vals[col] for col in info_cols]
    file_changed = True
    added_tickers.append(ticker)
    log_line(prefix + status + " : ADDED : " + row_str(ticker) + note)
  else:
    # Existing ticker :
    #   force_update = 1 -> set every field from Yahoo
    #   force_update = 0 -> fill only the empty fields
    # Either way, a field is never blanked out if Yahoo has nothing for it
    filled_any = False
    for col in info_cols:
      new_val = yahoo_vals[col]
      old_val = company_info_df.loc[ticker, col]
      if new_val is None:
        continue
      if (force_update == 1) or is_blank(old_val):
        if is_blank(old_val) or (str(old_val) != new_val):
          file_changed = True
        if is_blank(old_val):
          filled_any = True
        company_info_df.loc[ticker, col] = new_val
    if (force_update == 1):
      updated_tickers.append(ticker)
      log_line(prefix + status + " : UPDATED : " + row_str(ticker) + note)
    elif filled_any:
      filled_tickers.append(ticker)
      log_line(prefix + status + " : FILLED : " + row_str(ticker) + note)
    else:
      # Had empty fields, but Yahoo does not have them either (e.g. ETF sector)
      not_updated_count += 1
      log_line(prefix + status + " : NOTHING TO FILL : " + row_str(ticker) + note)
# -----------------------------------------------------------------------------

# -----------------------------------------------------------------------------
# Write the csv back (only if something changed)
# -----------------------------------------------------------------------------
logging.info("")
if not file_changed:
  logging.info("Nothing changed - " + company_info_file + " is left untouched")
else:
  shutil.copy2(company_info_file_full_path, company_info_bak_file_full_path)
  logging.info("Backed up the original to : " + str(company_info_bak_file_full_path))
  company_info_df.index.name = 'Ticker'
  try:
    # utf-8-sig -> UTF-8 with BOM, same as Excel's "CSV UTF-8"
    company_info_df.to_csv(company_info_file_full_path, index=True, encoding='utf-8-sig')
  except PermissionError:
    logging.error("Could not write " + str(company_info_file_full_path))
    logging.error("Is it open in Excel? Close it and rerun the script. The original file is unchanged.")
    sys.exit(1)
  logging.info("Updated : " + str(company_info_file_full_path))
# -----------------------------------------------------------------------------

# -----------------------------------------------------------------------------
# Summary
# -----------------------------------------------------------------------------
logging.info("")
logging.info("==================== Summary (force_update = " + str(force_update) + ") ====================")
logging.info("Tickers in Tracklist (unique)                     : " + str(len(processed)))
if (force_update == 1):
  logging.info("Found in Yahoo_Company_Info, updated              : " + str(len(updated_tickers)))
else:
  logging.info("Found in Yahoo_Company_Info, not updated          : " + str(not_updated_count))
  logging.info("Found in Yahoo_Company_Info, empty fields filled  : " + str(len(filled_tickers)))
logging.info("Not found in Yahoo_Company_Info, added            : " + str(len(added_tickers)))
logging.info("Failed (yfinance error / no data)                 : " + str(len(failed_tickers)))
if added_tickers:
  logging.info("Added  : " + ", ".join(added_tickers))
if filled_tickers:
  logging.info("Filled : " + ", ".join(filled_tickers))
if failed_tickers:
  logging.info("Failed : " + ", ".join(failed_tickers))
if missing_fields:
  logging.warning(f"{'Yahoo had Missing value(s) (left blank)' : <50}" + ": " + ", ".join(missing_fields))
logging.info("All Done...")
# -----------------------------------------------------------------------------
