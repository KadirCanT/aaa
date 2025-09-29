import datetime
from flask import Flask, render_template, request, session, redirect, url_for
import matplotlib
matplotlib.use('agg')
import mysql.connector
import matplotlib.pyplot as plt
import io
import base64
from flask import flash

app = Flask(__name__)
app.secret_key = 'your_secret_key'

def get_db_connection():
    return mysql.connector.connect(
        host="localhost",
        user="root",
        password="root",
        database="sakila"
    )

@app.route('/add_and_execute_query', methods=['POST'])
def add_and_execute_query():
    title = request.form.get('title')
    new_query = request.form.get('new_query')
    page_name = request.form.get('page_name')
    redirect_url = request.form.get('redirect_url')

    if not all([title, new_query, page_name]):
        flash("Eksik alanlar var!", "danger")
        return redirect(redirect_url)

    try:
        # Sorguyu kaydet ve id'yi sabit 99 olarak ayarla
        conn = get_db_connection()
        cursor = conn.cursor()
        table_name = f"queries_{page_name}"
        
        # Eğer id 99 zaten varsa, önce sil
        cursor.execute(f"DELETE FROM {table_name} WHERE id = 99")
        conn.commit()
        
        # Yeni sorguyu id=99 ile ekle
        cursor.execute(f"INSERT INTO {table_name} (id, title, query_text) VALUES (99, %s, %s)", (title, new_query))
        conn.commit()
        conn.close()

        # query.html sayfasına yönlendirme
        return redirect(url_for('query', report=page_name, query_id=99))
    except Exception as e:
        flash(f"Hata: {str(e)}", "danger")
        return redirect(redirect_url)

def test_db_connection():
    try:
        conn = get_db_connection()
        print("Database connection successful")
        conn.close()
    except Exception as e:
        print(f"Database connection failed: {e}")

# Test the database connection when the app starts
test_db_connection()

def initialize_default_queries():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM queries")
    count = cursor.fetchone()[0]
    if count == 0:
        for title, query in default_queries.values():
            cursor.execute("INSERT INTO queries (title, query_text) VALUES (%s, %s)", (title, query))
    conn.commit()
    conn.close()

def create_queries_table():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS queries (
            id INT AUTO_INCREMENT PRIMARY KEY,
            title VARCHAR(255) NOT NULL,
            query_text TEXT NOT NULL,
            type VARCHAR(255)
        )
    """)
    conn.commit()
    conn.close()

default_queries = {
    1: ("Query 1", "SELECT * FROM sys"),
    2: ("Query 2", "SELECT column1, column2 FROM your_table_2 WHERE condition"),
    3: ("Query 3", "SELECT column1, COUNT(*) FROM your_table_3 GROUP BY column1")
}

def get_all_queries():
    # Veritabanı bağlantısı açılıyor
    conn = get_db_connection()
    cursor = conn.cursor()

    # Veritabanından sorgular çekiliyor
    cursor.execute("SELECT id, title, query_text FROM queries_report1")
    queries = cursor.fetchall()

    # Sorguları dict formatında hazırlıyoruz
    query_dict = {}
    for row in queries:
        query_dict[row[0]] = (row[1], row[2])  # query_id => (title, query_text)
    
    conn.close()

    # Burada çekilen sorguları yazdırarak kontrol edebilirsin
    print("Fetched Queries:", query_dict)  # Bu çıktıyı kontrol et
    
    return query_dict


def add_new_query(title, query_text, page_name):
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        table_name = f"queries_{page_name}"
        cursor.execute(f"INSERT INTO {table_name} (title, query_text) VALUES (%s, %s)", (title, query_text))
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"Failed to add query: {str(e)}")

def get_queries_from_table(report_table):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(f"SELECT id, title, query_text FROM {report_table}")
    queries = cursor.fetchall()
    conn.close()
    return {id: (title, query_text) for id, title, query_text in queries}


@app.route('/')
def home():
    return render_template('home.html')

@app.route('/index')
def index():
    user_queries = get_all_queries()
    return render_template('index.html', default_queries=default_queries, user_queries=user_queries)

@app.route('/report1')
def report1():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT type, id, title, query_text FROM queries_report1")
    rows = cursor.fetchall()
    conn.close()

    grouped_queries = {}
    for query_type, query_id, title, query_text in rows:
        if query_type not in grouped_queries:
            grouped_queries[query_type] = []
        grouped_queries[query_type].append({
            'id': query_id,
            'title': title,
            'query_text': query_text
        })

    return render_template('report1.html', grouped_queries=grouped_queries)



@app.route('/report2')
def report2():
    queries = get_queries_by_page('report2')
    return render_template('report2.html', report2_queries=queries)

@app.route('/report3')
def report3():
    queries = get_queries_by_page('report3')
    return render_template('report3.html', report3_queries=queries)



@app.route('/custom_query', methods=['GET', 'POST'])
def custom_query():
    result = None
    error = None

    if request.method == 'POST':
        param_value = request.form.get('param_value')
        query_text = "SELECT * FROM your_table WHERE some_column = %s"

        if param_value:
            try:
                conn = get_db_connection()
                cursor = conn.cursor()
                cursor.execute(query_text, (param_value,))
                result = cursor.fetchall()
                conn.close()
                add_new_query(f"Custom Query with param {param_value}", query_text % param_value)
            except Exception as e:
                error = str(e)

    return render_template('custom_query.html', result=result, error=error)

@app.route('/copy_query/<int:query_id>', methods=['GET', 'POST'])
def copy_query(query_id):
    # Tüm kategorilere göre sorguları çek
    grouped_queries = get_grouped_queries()  # Kategorilere göre sorguları çeken fonksiyon
    query = get_query_by_id(query_id)  # type: ignore # Seçilen sorgunun detayları
    return render_template('copy_query.html', grouped_queries=grouped_queries, old_query=query.query_text)


def get_grouped_queries():
    query = "SELECT type, id, title, query_text FROM queries_report1"
    conn = get_db_connection()
    cursor = conn.cursor() # type: ignore
    cursor.execute(query)
    rows = cursor.fetchall()
    grouped = {}
    for row in rows:
        grouped.setdefault(row['type'], []).append(row)
    return grouped

@app.route('/save_new_query', methods=['POST'])
def save_new_query():
    title = request.form.get('title')
    new_query = request.form.get('new_query')
    redirect_url = request.form.get('redirect_url', url_for('index'))

    if title and new_query:
        add_new_query(title, new_query)

    return redirect(redirect_url)

@app.route('/add_query', methods=['POST'])
def add_query():
    title = request.form.get('title')
    new_query = request.form.get('new_query')
    page_name = request.form.get('page_name')
    query_type = request.form.get('type')  # 'type' alanını aldığınızdan emin olun
    redirect_url = request.form.get('redirect_url', url_for('index'))

    print(f"Title: {title}, Query: {new_query}, Page Name: {page_name}, Type: {query_type}")

    if not all([title, new_query, page_name, query_type]):
        print("Eksik bir alan var!")
        return redirect(redirect_url)

    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        table_name = f"queries_{page_name}"
        
        cursor.execute(f"INSERT INTO {table_name} (title, query_text, type) VALUES (%s, %s, %s)",
                       (title, new_query, query_type))
        conn.commit()
        print("Sorgu başarıyla eklendi.")
    except Exception as e:
        print(f"Failed to add query: {str(e)}")
    finally:
        conn.close()

    return redirect(redirect_url)






TABLE_NAMES = {
    'report1': 'queries_report1',
    'report2': 'queries_report2',
    'report3': 'queries_report3'
}

def get_queries_by_page(page_name):
    table_name = TABLE_NAMES.get(page_name)
    if not table_name:
        raise ValueError("Unknown page_name")
    
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(f"SELECT id, title, query_text FROM {table_name}")
    queries = cursor.fetchall()
    conn.close()
    return {id: (title, query_text) for id, title, query_text in queries}



@app.route('/query/<string:report>/<int:query_id>', methods=['GET', 'POST'])
def query(report, query_id):
    # Table name belirleme
    table_name = f"queries_{report}"

    # Geçerli report kontrolü
    valid_reports = ['report1', 'report2', 'report3']
    if report not in valid_reports:
        return "Invalid report specified", 400

    # Sorgu metnini al
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(f"SELECT query_text FROM {table_name} WHERE id = %s", (query_id,))
    result = cursor.fetchone()
    query_text = result[0] if result else ''

    # Şehir listesini al
    cursor.execute("SELECT id, name FROM sakila.user;")
    cities = [row[0] for row in cursor.fetchall()]
    conn.close()

    # Varsayılan değerler
    data = []
    columns = []
    error = None

    # POST yöntemi
    if request.method == 'POST':
        query_text = request.form['query']
        try:
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute(query_text)
            data = cursor.fetchall()
            columns = [desc[0] for desc in cursor.description]
            conn.close()
        except Exception as e:
            error = str(e)

    return render_template(
        'query.html',
        query_id=query_id,
        query=query_text,
        result=data,
        columns=columns,
        error=error,
        cities=cities,
        timestamp=datetime.datetime.now().timestamp()
    )

@app.route('/delete_query/<int:query_id>', methods=['POST'])
def delete_query(query_id):
    report_table = request.form.get('report_table')  # Hangi rapordan silinecek?
    redirect_url = request.form.get('redirect_url', url_for('home'))
    
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        if report_table:  # Hangi tablo olduğunu kontrol et
            cursor.execute(f"DELETE FROM {report_table} WHERE id = %s", (query_id,))
        
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"Failed to delete query: {e}")
    
    return redirect(redirect_url)

from flask import jsonify

@app.route('/plot/<int:query_id>')
def plot(query_id):
    all_queries = {**default_queries, **get_all_queries()}
    query_data = all_queries.get(query_id)
    if not query_data:
        return "No query found for this ID", 400

    query_title, query_text = query_data
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(query_text)
        result = cursor.fetchall()
        columns = [desc[0] for desc in cursor.description]
    except Exception as e:
        return f"Error executing query: {str(e)}", 500
    finally:
        conn.close()

    if not result:
        return "No data returned from the query", 400

    x_data = [row[0] for row in result]
    y_columns = columns[1:]
    y_data = [[row[i] for row in result] for i in range(1, len(columns))]

    return render_template('plot.html', query_title=query_title, x_data=x_data, y_columns=y_columns, y_data=y_data)

@app.route('/plot_sql', methods=['POST'])
def plot_sql():
    query_title = request.form.get("query_title", "Ad Hoc Query")
    query_text = request.form.get("query_text")

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(query_text)
    result = cursor.fetchall()
    columns = [desc[0] for desc in cursor.description]
    conn.close()

    x_data = [row[0] for row in result]
    y_columns = columns[1:]
    y_data = [[row[i] for row in result] for i in range(1, len(columns))]

    # Chart type dict to pass to template
    chart_types = {col: request.form.get(f"chart_type_{col}", "line") for col in y_columns}

    return render_template(
        'plot.html',
        query_title=query_title,
        x_data=x_data,
        y_columns=y_columns,
        y_data=y_data,
        chart_types=chart_types
    )


@app.route('/run_query', methods=['POST'])
def run_query():
    if request.method == 'POST':
        # Formdan alınan veriler
        new_query = request.form['new_query']
        
        # MySQL'e bağlanma
        connection = mysql.connector.connect(
            host="localhost",
        user="root",
        password="root",
        database="sakila"
        )
        cursor = connection.cursor()
        
        try:
            # SQL sorgusunu çalıştırma
            cursor.execute(new_query)
            results = cursor.fetchall()
            
            # Sonuçları HTML'de gösterecek şekilde formatlama
            result_list = [dict(zip([column[0] for column in cursor.description], row)) for row in results]
            
            # Bağlantıyı kapatma
            cursor.close()
            connection.close()
            
            # Sonuçları gösteren bir sayfaya yönlendirme
            return render_template('deneme.html', results=result_list, query=new_query)
        
        except Exception as e:
            # Hata durumunda bir hata mesajı gösterme
            cursor.close()
            connection.close()
            return f"Bir hata oluştu: {e}"

@app.route('/execute_query', methods=['POST'])
def execute_query():
    if 'new_query2' not in request.form or not request.form['new_query2'].strip():
        return "Error: 'new_query2' parametresi eksik!"

    query = request.form['new_query2']
    connection = None

    try:
        connection = mysql.connector.connect(
            host="localhost",
            user="root",
            password="root",
            database="sakila"
        )
        cursor = connection.cursor()
        cursor.execute(query)
        results = cursor.fetchall()
    
        # Sonuçları HTML'de gösterecek şekilde formatlama
        result_list = [dict(zip([column[0] for column in cursor.description], row)) for row in results]
      
        return render_template('report1.html', result=result_list, error=None )
    except Exception as e:
        return render_template('report1.html', error=str(e), grouped_queries=[])

    finally:
        if connection:
            connection.close()


if __name__ == '__main__':
    create_queries_table()
    initialize_default_queries()
    app.run(host="0.0.0.0", port=8000, debug=True)
