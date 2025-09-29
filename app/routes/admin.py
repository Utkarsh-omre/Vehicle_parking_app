from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from app import db
from app.models import User, ParkingLot, ParkingSpot, Reservation
from functools import wraps
from datetime import datetime
from sqlalchemy.types import String

bp = Blueprint('admin', __name__, url_prefix='/admin')

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_admin:
            flash('You need to be an admin to access this page.')
            return redirect(url_for('main.index'))
        return f(*args, **kwargs)
    return decorated_function

@bp.route('/')
@login_required
@admin_required
def dashboard():
    parking_lots = ParkingLot.query.all()
    users = User.query.filter_by(is_admin=False).all()
    total_spots = sum(lot.number_of_spots for lot in parking_lots)
    occupied_spots = ParkingSpot.query.filter_by(status='O').count()
    return render_template('admin/dashboard.html',
                         parking_lots=parking_lots,
                         users=users,
                         total_spots=total_spots,
                         occupied_spots=occupied_spots)

@bp.route('/parking-lot/new', methods=['GET', 'POST'])
@login_required
@admin_required
def create_parking_lot():
    if request.method == 'POST':
        lot = ParkingLot(
            prime_location_name=request.form['location_name'],
            price=float(request.form['price']),
            address=request.form['address'],
            pin_code=request.form['pin_code'],
            number_of_spots=int(request.form['number_of_spots'])
        )
        db.session.add(lot)
        db.session.commit()

        # Create parking spots for the lot
        for _ in range(lot.number_of_spots):
            spot = ParkingSpot(lot_id=lot.id)
            db.session.add(spot)
        db.session.commit()

        flash('Parking lot created successfully!')
        return redirect(url_for('admin.dashboard'))

    return render_template('admin/create_parking_lot.html')

@bp.route('/parking-lot/<int:id>/edit', methods=['GET', 'POST'])
@login_required
@admin_required
def edit_parking_lot(id):
    lot = ParkingLot.query.get_or_404(id)
    
    if request.method == 'POST':
        lot.prime_location_name = request.form['location_name']
        lot.price = float(request.form['price'])
        lot.address = request.form['address']
        lot.pin_code = request.form['pin_code']
        new_spots = int(request.form['number_of_spots'])
        
        # Handle spot count changes
        current_spots = lot.spots.count()
        if new_spots > current_spots:
            # Add new spots
            for _ in range(new_spots - current_spots):
                spot = ParkingSpot(lot_id=lot.id)
                db.session.add(spot)
        elif new_spots < current_spots:
            # Remove unoccupied spots
            spots_to_remove = lot.spots.filter_by(status='A').limit(current_spots - new_spots).all()
            for spot in spots_to_remove:
                db.session.delete(spot)
        
        lot.number_of_spots = new_spots
        db.session.commit()
        flash('Parking lot updated successfully!')
        return redirect(url_for('admin.dashboard'))
    
    return render_template('admin/edit_parking_lot.html', lot=lot)

@bp.route('/parking-lot/<int:id>/delete', methods=['POST'])
@login_required
@admin_required
def delete_parking_lot(id):
    lot = ParkingLot.query.get_or_404(id)
    
    # Check if any spots are occupied
    if lot.spots.filter_by(status='O').first():
        flash('Cannot delete parking lot with occupied spots!')
        return redirect(url_for('admin.dashboard'))
    
    # Delete all spots and the lot
    for spot in lot.spots:
        db.session.delete(spot)
    db.session.delete(lot)
    db.session.commit()
    
    flash('Parking lot deleted successfully!')
    return redirect(url_for('admin.dashboard'))

@bp.route('/users')
@login_required
@admin_required
def users():
    users = User.query.filter_by(is_admin=False).all()
    return render_template('admin/users.html', users=users)

@bp.route('/spots')
@login_required
@admin_required
def spots():
    search_query = request.args.get('search', '')
    if search_query:
        # Use case-insensitive partial matching for both location and spot number
        spots = ParkingSpot.query.join(ParkingLot).filter(
            (ParkingLot.prime_location_name.ilike(f'%{search_query}%')) |
            (ParkingSpot.id.cast(String).ilike(f'%{search_query}%'))
        ).all()
    else:
        spots = ParkingSpot.query.join(ParkingLot).all()
    return render_template('admin/spots.html', spots=spots)

@bp.route('/spot/<int:id>')
@login_required
@admin_required
def view_spot(id):
    spot = ParkingSpot.query.get_or_404(id)
    current_reservation = None
    if spot.status == 'O':
        current_reservation = Reservation.query.filter_by(
            spot_id=spot.id,
            leaving_timestamp=None
        ).first()
    return render_template('admin/view_spot.html', 
                         spot=spot, 
                         current_reservation=current_reservation,
                         now=datetime.now())

@bp.route('/spot/<int:id>/delete', methods=['POST'])
@login_required
@admin_required
def delete_spot(id):
    spot = ParkingSpot.query.get_or_404(id)
    
    if spot.status == 'O':
        flash('Cannot delete an occupied parking spot!')
        return redirect(url_for('admin.view_spot', id=id))
    
    db.session.delete(spot)
    db.session.commit()
    
    flash('Parking spot deleted successfully!')
    return redirect(url_for('admin.spots')) 