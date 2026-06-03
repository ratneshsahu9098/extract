import tempfile
from pathlib import Path
from decimal import Decimal
from concurrent.futures import ThreadPoolExecutor, as_completed

import streamlit as st
import plotly.express as px
import plotly.graph_objects as go

from pdf_extracter.config import Config
from pdf_extracter.extractor import extract_text, extract_invoice
from pdf_extracter.parser import parse_all
from pdf_extracter.validator import validate_invoice
from pdf_extracter.forms import build_all_forms
from pdf_extracter.exporter import export_all
from pdf_extracter.database import InvoiceDB
from pdf_extracter.form_filler import write_all_form_reports, generate_filled_form_text
from pdf_extracter.pdf_filler import fill_all_mapped_forms, get_form_fields, fill_pdf_form
from pdf_extracter.table_extractor import extract_and_parse
from pdf_extracter.invoice_pdf_generator import generate_filled_invoice_pdf
from pdf_extracter.logger import get_logger

st.set_page_config(page_title="PDF-to-Form Auto Fill", layout="wide", initial_sidebar_state="collapsed")

CUSTOM_CSS = """
<style>
.stApp .stFileUploader [data-testid='stFileDropzone'] {
    border: 2px dashed #4a90d9;
    border-radius: 12px;
    padding: 2rem;
    background: rgba(74, 144, 217, 0.05);
    transition: all 0.2s;
}
.stApp .stFileUploader [data-testid='stFileDropzone']:hover {
    background: rgba(74, 144, 217, 0.1);
    border-color: #2a70b9;
}
[data-testid="stMetricValue"] {
    font-weight: 700;
}
.stTabs [data-baseweb="tab-list"] {
    gap: 4px;
}
.stTabs [data-baseweb="tab"] {
    padding: 8px 16px;
    border-radius: 6px 6px 0 0;
}
.stProgress > div > div > div > div {
    background: linear-gradient(90deg, #4a90d9, #357abd);
}
</style>
"""
st.markdown(CUSTOM_CSS, unsafe_allow_html=True)

st.title("PDF-to-Form Auto Fill System")
st.markdown("*Upload a PDF. Extract the data. Fill the form automatically.*")

if "extracted_data" not in st.session_state:
    st.session_state.extracted_data = None
if "edited_data" not in st.session_state:
    st.session_state.edited_data = None
if "export_paths" not in st.session_state:
    st.session_state.export_paths = None
if "batch_results" not in st.session_state:
    st.session_state.batch_results = None
if "current_file" not in st.session_state:
    st.session_state.current_file = ""
if "filled_pdfs" not in st.session_state:
    st.session_state.filled_pdfs = None
if "table_result" not in st.session_state:
    st.session_state.table_result = None
if "dark_mode" not in st.session_state:
    st.session_state.dark_mode = False

with st.sidebar:
    st.markdown("### ⚙️ Settings")
    st.session_state.dark_mode = st.toggle("🌙 Dark mode", value=st.session_state.dark_mode)
    st.divider()
    st.markdown("**About**")
    st.markdown("v1.0 — PDF-to-Form Auto Fill")
    st.markdown("Extracts, validates, and exports invoice data.")

    if st.session_state.extracted_data:
        st.divider()
        st.markdown("**Current Invoice**")
        data = st.session_state.extracted_data
        st.markdown(f"`{data.invoice_no or 'N/A'}`")
        st.markdown(f"`{data.party_name or 'N/A'}`")
        if data.amount:
            st.markdown(f"**₹{data.amount:,.2f}**")

if st.session_state.dark_mode:
    st.markdown("""
    <style>
    .stApp { background: #0e1117; color: #e0e0e0; }
    .stApp header { background: #1e2029 !important; }
    .stTabs [data-baseweb="tab"] { color: #e0e0e0; }
    .stTabs [aria-selected="true"] { background: #1e2029; }
    </style>
    """, unsafe_allow_html=True)

cfg = Config()
db = InvoiceDB(cfg.db_path)

tab_upload, tab_batch, tab_review, tab_forms, tab_fill, tab_export, tab_analytics, tab_history = st.tabs(
    ["Upload", "Batch", "Review", "Forms", "Fill PDF", "Export", "Analytics", "History"]
)


def process_single_pdf(uploaded_file, config=None):
    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
        tmp.write(uploaded_file.getvalue())
        tmp_path = tmp.name

    try:
        raw_text, source = extract_text(tmp_path, config)
        parsed = parse_all(raw_text)
        data = extract_invoice(tmp_path, parsed, config)

        tables = extract_and_parse(tmp_path)

        is_dup = db.is_duplicate(data.invoice_no) if data.invoice_no else False

        if data.invoice_no and not is_dup:
            db.save(data, source_file=uploaded_file.name)

        return {
            "success": True,
            "file": uploaded_file.name,
            "data": data,
            "table_result": tables,
            "is_duplicate": is_dup,
            "validation": validate_invoice(data),
        }
    except Exception as e:
        return {
            "success": False,
            "file": uploaded_file.name,
            "error": str(e),
        }
    finally:
        Path(tmp_path).unlink(missing_ok=True)


with tab_upload:
    st.header("Upload PDF Invoice")

    uploaded_file = st.file_uploader("Choose a PDF file", type="pdf")

    if uploaded_file is not None:
        col1, col2 = st.columns([3, 1])
        with col1:
            st.write(f"📄 {uploaded_file.name}")
        with col2:
            st.write(f"{uploaded_file.size / 1024:.1f} KB")

        if st.button("Process", type="primary"):
            with st.spinner("Extracting..."):
                result = process_single_pdf(uploaded_file, cfg)
                if result["success"]:
                    st.session_state.extracted_data = result["data"]
                    st.session_state.edited_data = result["data"].to_dict()
                    st.session_state.current_file = uploaded_file.name
                    st.session_state.export_paths = None
                    st.session_state.filled_pdfs = None
                    st.session_state.table_result = result["table_result"]

                    if result["is_duplicate"]:
                        st.warning(f"⚠️ Duplicate: {result['data'].invoice_no}")
                    st.success(f"Extracted from {uploaded_file.name}")
                    st.rerun()
                else:
                    st.error(f"Error: {result['error']}")


with tab_batch:
    st.header("Batch Process Multiple PDFs")

    uploaded_files = st.file_uploader(
        "Select multiple PDF files", type="pdf", accept_multiple_files=True
    )

    if uploaded_files and st.button("Process All", type="primary"):
        results = []
        progress_bar = st.progress(0)
        status_text = st.empty()

        with ThreadPoolExecutor(max_workers=4) as executor:
            futures = {
                executor.submit(process_single_pdf, f, cfg): f
                for f in uploaded_files
            }
            for i, future in enumerate(as_completed(futures)):
                results.append(future.result())
                progress = (i + 1) / len(uploaded_files)
                progress_bar.progress(progress)
                status_text.text(f"Processed {i+1}/{len(uploaded_files)}")

        st.session_state.batch_results = results
        st.success(f"Processed {len(results)} files")

    if st.session_state.batch_results:
        st.subheader("Batch Results")
        results = st.session_state.batch_results

        success_count = sum(1 for r in results if r["success"])
        fail_count = len(results) - success_count
        dup_count = sum(1 for r in results if r.get("is_duplicate"))

        col1, col2, col3, col4 = st.columns(4)
        col1.metric("Total", len(results))
        col2.metric("Success", success_count)
        col3.metric("Duplicates", dup_count)
        col4.metric("Failed", fail_count)

        for result in results:
            if result["success"]:
                data = result["data"]
                dup = " ⚠️" if result["is_duplicate"] else ""
                pct = result["validation"]["completeness_pct"]
                with st.expander(f"📄 {result['file']}{dup}"):
                    st.json(data.to_dict(), expanded=False)
                    st.write(f"Completeness: {pct}%")
                    if result["is_duplicate"]:
                        st.warning("Duplicate invoice")
            else:
                with st.expander(f"❌ {result['file']}"):
                    st.error(result["error"])


with tab_review:
    st.header("Review Extracted Data")

    if st.session_state.extracted_data is None:
        st.info("No data extracted yet. Upload and process a PDF first.")
    else:
        data = st.session_state.extracted_data
        validation = validate_invoice(data)

        if st.session_state.current_file:
            st.markdown(f"**Source:** {st.session_state.current_file}")

        st.subheader("Extracted Fields")
        edited = {}
        cols = st.columns(2)
        field_names = [
            ("invoice_no", "Invoice No"),
            ("invoice_date", "Invoice Date"),
            ("gstin", "GSTIN"),
            ("vehicle_no", "Vehicle No"),
            ("party_name", "Party Name"),
            ("origin", "Origin"),
            ("destination", "Destination"),
            ("amount", "Amount"),
        ]

        for i, (key, label) in enumerate(field_names):
            col = cols[i % 2]
            current_val = st.session_state.edited_data.get(key, "")
            if current_val is None:
                current_val = ""
            edited[key] = col.text_input(
                label,
                value=str(current_val),
                key=f"edit_{key}",
            )

        if st.button("Save Changes"):
            st.session_state.edited_data = edited
            st.success("Changes saved!")

        st.divider()
        st.subheader("Validation Results")
        for field, (valid, msg) in validation["fields"].items():
            icon = "✅" if valid else "❌"
            st.write(f"{icon} **{field}**: {msg}")
        st.write(f"**Completeness:** {validation['completeness_pct']}%")

        if st.session_state.extracted_data.invoice_no:
            if db.is_duplicate(st.session_state.extracted_data.invoice_no):
                st.warning(f"⚠️ Duplicate: '{st.session_state.extracted_data.invoice_no}' exists")
                with st.expander("See existing records"):
                    for rec in db.find_duplicates(st.session_state.extracted_data.invoice_no):
                        st.json(rec)

        if st.session_state.table_result:
            st.divider()
            st.subheader(f"Line Items ({st.session_state.table_result.item_count})")
            table = st.session_state.table_result
            if table.items:
                st.dataframe(
                    [item.to_dict() for item in table.items],
                    use_container_width=True,
                )
                if table.total is not None:
                    st.write(f"**Table Total:** {table.total}")
            else:
                st.info("No line items detected.")


with tab_forms:
    st.header("Auto-Fill Forms")

    if st.session_state.extracted_data is None:
        st.info("No data extracted yet.")
    else:
        data = st.session_state.extracted_data
        edited_data = st.session_state.edited_data

        for key, val in edited_data.items():
            if val == "" or val == "None":
                setattr(data, key, None)
            else:
                setattr(data, key, val)

        forms = build_all_forms(data)
        form_tabs = st.tabs([f.name for f in forms])

        for form_tab, form in zip(form_tabs, forms):
            with form_tab:
                st.subheader(form.name)

                complete = form.is_complete()
                missing = form.missing_required()

                if missing:
                    st.warning(f"Missing required: {', '.join(missing)}")

                for field in form.fields:
                    col1, col2 = st.columns([1, 3])
                    with col1:
                        req = " *" if field.required else ""
                        st.markdown(f"**{field.label}{req}**")
                    with col2:
                        if field.value is not None:
                            st.code(f"{field.value}", language="text")
                        else:
                            st.markdown("*Not found*")

                if complete:
                    st.success(f"✅ {form.name} ready")
                else:
                    st.error("⛔ Fill missing required fields first")

                st.text_area(
                    "Preview",
                    generate_filled_form_text(data, form.name),
                    height=250,
                    key=f"preview_{form.name}",
                )


with tab_fill:
    st.header("Fill PDF Form Templates")

    if st.session_state.extracted_data is None:
        st.info("No data extracted yet.")
    else:
        data = st.session_state.extracted_data
        edited_data = st.session_state.edited_data
        for key, val in edited_data.items():
            if val == "" or val == "None":
                setattr(data, key, None)
            else:
                setattr(data, key, val)

        templates_dir = Path("templates")
        templates_dir.mkdir(exist_ok=True)
        template_files = list(templates_dir.glob("*.pdf"))

        if not template_files:
            st.info(
                "No PDF form templates found. "
                "Place your fillable PDF forms in the `templates/` directory."
            )
        else:
            st.markdown(f"**{len(template_files)}** template(s) found in `templates/`")

            for tmpl in template_files:
                with st.expander(f"📄 {tmpl.name}"):
                    try:
                        form_fields = get_form_fields(tmpl)
                    except Exception:
                        form_fields = {}

                    if not form_fields:
                        st.warning("No AcroForm fields detected or not a fillable PDF form")
                        continue

                    st.write("Form fields detected:")
                    field_cols = st.columns(2)
                    field_mapping = {}
                    for i, ff in enumerate(form_fields):
                        col = field_cols[i % 2]
                        guessed = ff.lower().replace(" ", "_")
                        field_mapping[ff] = col.text_input(
                            f"Map → {ff}",
                            value=guessed,
                            key=f"map_{tmpl.stem}_{ff}",
                        )

                    if st.button(f"Fill {tmpl.name}", type="primary", key=f"fill_{tmpl.stem}"):
                        field_values = {}
                        for form_field, invoice_field in field_mapping.items():
                            val = getattr(data, invoice_field, None)
                            if val is None:
                                for f in ["invoice_no", "invoice_date", "gstin", "vehicle_no",
                                          "party_name", "origin", "destination", "amount"]:
                                    if f.replace("_", "").lower() in invoice_field.replace("_", "").lower() or \
                                       invoice_field.replace("_", "").lower() in f.replace("_", "").lower():
                                        val = getattr(data, f, None)
                                        break
                            field_values[form_field] = str(val) if val is not None else ""

                        output_dir = Path("output/filled_forms")
                        output_path = output_dir / f"{tmpl.stem}_filled.pdf"

                        try:
                            result_path = fill_pdf_form(tmpl, field_values, output_path)
                            st.success(f"✅ Saved: `{result_path}`")
                            st.session_state.filled_pdfs = result_path
                        except Exception as e:
                            st.error(f"Failed: {e}")

        if st.session_state.filled_pdfs:
            st.divider()
            st.success(f"Last filled: `{st.session_state.filled_pdfs}`")


with tab_export:
    st.header("Export Data")

    if st.session_state.extracted_data is None:
        st.info("No data to export yet.")
    else:
        data = st.session_state.extracted_data
        edited_data = st.session_state.edited_data

        for key, val in edited_data.items():
            if val == "" or val == "None":
                setattr(data, key, None)
            else:
                setattr(data, key, val)

        col_left, col_right = st.columns([1, 1])

        with col_left:
            export_format = st.selectbox(
                "Export format", ["CSV", "JSON", "Excel", "All"]
            )
            include_form_reports = st.checkbox("Include form reports (.txt)", value=True)

            if st.button("Export Data", type="primary"):
                output_dir = Path("output")

                try:
                    paths = {}
                    if export_format == "All" or export_format == "CSV":
                        paths["csv"] = export_all(data, output_dir)["csv"]
                    if export_format == "All" or export_format == "JSON":
                        paths["json"] = export_all(data, output_dir)["json"]
                    if export_format == "All" or export_format == "Excel":
                        paths["excel"] = export_all(data, output_dir)["excel"]

                    if include_form_reports:
                        report_paths = write_all_form_reports(data, output_dir)
                        for p in report_paths:
                            paths[p.stem] = p

                    export_dir = output_dir.resolve()
                    st.success(f"Exported to: {export_dir}")
                    for fmt, path in paths.items():
                        st.write(f"  • {fmt}: `{path.name}`")
                except Exception as e:
                    st.error(f"Export failed: {e}")

        with col_right:
            st.subheader("Generate Filled Invoice PDF")
            if st.button("Generate Invoice PDF", type="secondary"):
                output_dir = Path("output")
                safe_name = "".join(
                    c if c.isalnum() or c in "-_" else "_"
                    for c in (data.invoice_no or "invoice")
                )
                output_path = output_dir / f"{safe_name}_invoice.pdf"
                try:
                    result_path = generate_filled_invoice_pdf(data, output_path)
                    st.success(f"✅ Generated: `{result_path}`")
                except Exception as e:
                    st.error(f"Generation failed: {e}")


with tab_analytics:
    st.header("Extraction Analytics")

    stats = db.get_stats()
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Total Invoices", stats["total_invoices"])
    col2.metric("Total Amount", f"₹{stats['total_amount']:,.0f}")
    col3.metric("Missing GSTIN", stats["missing_gstin"])
    col4.metric("Missing Vehicles", stats["missing_vehicle"])

    records = db.get_all(limit=1000)

    if records:
        import pandas as pd
        df = pd.DataFrame(records)
        df["extracted_at"] = pd.to_datetime(df["extracted_at"])
        df["date"] = df["extracted_at"].dt.date
        df["amount"] = pd.to_numeric(df["amount"], errors="coerce").fillna(0)

        st.subheader("Daily Extraction Volume")
        daily_counts = df.groupby("date").size().reset_index(name="count")
        fig = px.bar(
            daily_counts,
            x="date",
            y="count",
            labels={"date": "Date", "count": "Invoices"},
            height=300,
        )
        fig.update_layout(margin=dict(l=20, r=20, t=20, b=20))
        st.plotly_chart(fig, use_container_width=True)

        col_a, col_b = st.columns(2)

        with col_a:
            st.subheader("Amount Distribution")
            fig2 = px.histogram(
                df,
                x="amount",
                nbins=20,
                labels={"amount": "Invoice Amount (₹)"},
                height=300,
            )
            fig2.update_layout(margin=dict(l=20, r=20, t=20, b=20))
            st.plotly_chart(fig2, use_container_width=True)

        with col_b:
            st.subheader("Top Parties")
            party_stats = (
                df.groupby("party_name")
                .agg(count=("id", "count"), total=("amount", "sum"))
                .sort_values("total", ascending=False)
                .head(10)
                .reset_index()
            )
            if not party_stats.empty:
                fig3 = px.bar(
                    party_stats,
                    x="party_name",
                    y="total",
                    labels={"party_name": "", "total": "Total (₹)"},
                    height=300,
                )
                fig3.update_layout(
                    margin=dict(l=20, r=20, t=20, b=80),
                    xaxis_tickangle=-45,
                )
                st.plotly_chart(fig3, use_container_width=True)

        st.subheader("Completeness Overview")
        if st.session_state.batch_results:
            completeness = [
                r["validation"]["completeness_pct"]
                for r in st.session_state.batch_results
                if r["success"]
            ]
            if completeness:
                fig4 = px.histogram(
                    x=completeness,
                    nbins=10,
                    labels={"x": "Completeness %"},
                    height=250,
                )
                fig4.update_layout(margin=dict(l=20, r=20, t=20, b=20))
                st.plotly_chart(fig4, use_container_width=True)
    else:
        st.info("No data yet. Process some invoices to see analytics.")


with tab_history:
    st.header("Processing History")

    search_query = st.text_input("🔍 Search", placeholder="Search by invoice no, party, GSTIN...")
    records = db.search(search_query) if search_query else db.get_all()

    if records:
        st.dataframe(
            [
                {
                    "ID": r["id"],
                    "Invoice No": r["invoice_no"],
                    "Date": r["invoice_date"],
                    "Party": r["party_name"],
                    "Amount": r["amount"],
                    "Source": r["source_file"],
                    "Extracted At": r["extracted_at"][:19],
                }
                for r in records
            ],
            use_container_width=True,
        )

        delete_id = st.number_input("Delete record by ID:", min_value=0, step=1)
        if delete_id > 0 and st.button("Delete", type="secondary"):
            if db.delete(delete_id):
                st.success(f"Deleted record {delete_id}")
                st.rerun()
            else:
                st.error(f"Record {delete_id} not found")
    else:
        st.info("No records in database yet.")
