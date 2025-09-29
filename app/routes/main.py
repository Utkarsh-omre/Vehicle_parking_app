from datetime import datetime
from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from app import db
from app.models import ParkingLot, ParkingSpot, Reservation

bp = Blueprint('main', __name__)

def reservation_to_dict(reservation):
    return {
        'id': reservation.id,
        'spot_id': reservation.spot_id,
        'parking_timestamp': reservation.parking_timestamp.strftime('%Y-%m-%d %H:%M:%S') if reservation.parking_timestamp else None,
        'leaving_timestamp': reservation.leaving_timestamp.strftime('%Y-%m-%d %H:%M:%S') if reservation.leaving_timestamp else None,
        'parking_cost': float(reservation.parking_cost) if reservation.parking_cost else None,
        'lot_name': reservation.spot.lot.prime_location_name if reservation.spot and reservation.spot.lot else None
    }

@bp.route('/')
def index():
    parking_lots = ParkingLot.query.all()
    return render_template('main/index.html', parking_lots=parking_lots)

@bp.route('/dashboard')
@login_required
def dashboard():
    active_reservation = Reservation.query.filter_by(
        user_id=current_user.id,
        leaving_timestamp=None
    ).first()
    
    past_reservations = Reservation.query.filter(
        Reservation.user_id == current_user.id,
        Reservation.leaving_timestamp != None
    ).order_by(Reservation.parking_timestamp.desc()).all()
    
    # Convert past reservations to dictionaries for JSON serialization
    past_reservations_dict = [{
        'parking_timestamp': r.parking_timestamp.strftime('%Y-%m-%d %H:%M:%S'),
        'leaving_timestamp': r.leaving_timestamp.strftime('%Y-%m-%d %H:%M:%S'),
        'parking_cost': float(r.parking_cost) if r.parking_cost else 0,
        'location': r.spot.lot.prime_location_name
    } for r in past_reservations]
    
    return render_template('main/dashboard.html',
                         active_reservation=active_reservation,
                         past_reservations=past_reservations,
                         past_reservations_json=past_reservations_dict)

@bp.route('/parking-lot/<int:id>')
@login_required
def view_parking_lot(id):
    lot = ParkingLot.query.get_or_404(id)
    return render_template('main/view_parking_lot.html', lot=lot)

@bp.route('/reserve/<int:lot_id>', methods=['POST'])
@login_required
def reserve_spot(lot_id):
    lot = ParkingLot.query.get_or_404(lot_id)
    
    # Check if user already has an active reservation
    active_reservation = Reservation.query.filter_by(
        user_id=current_user.id,
        leaving_timestamp=None
    ).first()
    
    if active_reservation:
        flash('You already have an active reservation!')
        return redirect(url_for('main.dashboard'))
    
    # Find first available spot in the lot
    spot = ParkingSpot.query.filter_by(lot_id=lot_id, status='A').first()
    
    if not spot:
        flash('No available spots in this parking lot!')
        return redirect(url_for('main.view_parking_lot', id=lot_id))
    
    # Create reservation and update spot status
    reservation = Reservation(spot_id=spot.id, user_id=current_user.id)
    spot.status = 'O'
    
    db.session.add(reservation)
    db.session.commit()
    
    flash('Spot reserved successfully!')
    return redirect(url_for('main.dashboard'))

@bp.route('/release/<int:reservation_id>', methods=['POST'])
@login_required
def release_spot(reservation_id):
    reservation = Reservation.query.get_or_404(reservation_id)
    
    if reservation.user_id != current_user.id:
        flash('Unauthorized action!')
        return redirect(url_for('main.dashboard'))
    
    if reservation.leaving_timestamp:
        flash('This reservation is already completed!')
        return redirect(url_for('main.dashboard'))
    
    # Calculate parking duration and cost
    reservation.leaving_timestamp = datetime.utcnow()
    duration = (reservation.leaving_timestamp - reservation.parking_timestamp).total_seconds() / 3600.0  # hours
    reservation.parking_cost = duration * reservation.spot.lot.price
    
    # Update spot status
    spot = reservation.spot
    spot.status = 'A'
    
    db.session.commit()
    
    flash(f'Spot released. Total cost: ${reservation.parking_cost:.2f}')
    return redirect(url_for('main.dashboard'))

@bp.route('/available-spots')
@login_required
def available_spots():
    available_spots = ParkingSpot.query.join(ParkingLot).filter_by(status='A').all()
    return render_template('main/available_spots.html', available_spots=available_spots)

@bp.route('/my-reservations')
@login_required
def my_reservations():
    active_reservations = Reservation.query.filter_by(
        user_id=current_user.id,
        leaving_timestamp=None
    ).all()
    past_reservations = Reservation.query.filter(
        Reservation.user_id == current_user.id,
        Reservation.leaving_timestamp != None
    ).all()
    return render_template('main/my_reservations.html', 
                         active_reservations=active_reservations,
                         past_reservations=past_reservations) 